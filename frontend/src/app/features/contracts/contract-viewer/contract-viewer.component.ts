import { Component, OnInit, OnDestroy, ElementRef, ViewChild } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../../core/services/api.service';

interface Clause {
  id: string;
  clause_type: string;
  clause_text: string;
  page_number: number | null;
  paragraph_index: number | null;
  classification_confidence: number | null;
}

/**
 * ContractViewerComponent — split-pane PDF viewer with clause highlighting.
 *
 * Left pane: PDF.js canvas rendering. Right pane: scrollable clause list.
 * Clicking a clause navigates the PDF to the corresponding page.
 */
@Component({
  selector: 'app-contract-viewer',
  templateUrl: './contract-viewer.component.html',
  styleUrls: ['./contract-viewer.component.scss'],
})
export class ContractViewerComponent implements OnInit, OnDestroy {
  @ViewChild('pdfCanvas') pdfCanvas!: ElementRef<HTMLCanvasElement>;

  contractId = '';
  clauses: Clause[] = [];
  filteredClauses: Clause[] = [];
  selectedClause: Clause | null = null;
  currentPage = 1;
  totalPages = 0;
  loading = true;
  pdfLoading = true;
  clauseFilter = '';
  clauseTypeFilter = '';
  availableClauseTypes: string[] = [];

  private pdfDoc: any = null;
  private renderTask: any = null;

  constructor(
    private route: ActivatedRoute,
    private api: ApiService,
  ) {}

  ngOnInit(): void {
    this.contractId = this.route.snapshot.paramMap.get('id') ?? '';
    this.loadClauses();
    this.loadPdf();
  }

  ngOnDestroy(): void {
    this.renderTask?.cancel();
    this.pdfDoc?.destroy();
  }

  loadClauses(): void {
    this.api.get<{ items: Clause[] }>(`/contracts/${this.contractId}/clauses`, { page_size: 200 })
      .subscribe({
        next: (response) => {
          this.clauses = response.items;
          this.filteredClauses = response.items;
          this.availableClauseTypes = [...new Set(response.items.map((c) => c.clause_type))];
          this.loading = false;
        },
        error: () => {
          this.loading = false;
        },
      });
  }

  async loadPdf(): Promise<void> {
    try {
      // Dynamic import to keep bundle lean — pdfjs-dist is already installed
      const pdfjsLib = await import('pdfjs-dist');

      // Point the worker at the bundled worker; use a CDN fallback so it always resolves
      pdfjsLib.GlobalWorkerOptions.workerSrc =
        `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjsLib.version}/pdf.worker.min.mjs`;

      const pdfUrl = `/api/v1/contracts/${this.contractId}/file`;

      // Read JWT from localStorage (same key used by auth.reducer.ts)
      const token = localStorage.getItem('access_token');
      const headers: HeadersInit = token ? { Authorization: `Bearer ${token}` } : {};
      const response = await fetch(pdfUrl, { headers });
      if (!response.ok) {
        console.warn('PDF fetch failed:', response.status);
        this.pdfLoading = false;
        return;
      }
      const arrayBuffer = await response.arrayBuffer();
      const loadingTask = pdfjsLib.getDocument({ data: arrayBuffer });
      this.pdfDoc = await loadingTask.promise;
      this.totalPages = this.pdfDoc.numPages;
      this.pdfLoading = false;
      this.renderPage(this.currentPage);
    } catch (err) {
      console.warn('PDF.js load error:', err);
      this.pdfLoading = false;
    }
  }

  filterClauses(): void {
    this.filteredClauses = this.clauses.filter((c) => {
      const matchType = !this.clauseTypeFilter || c.clause_type === this.clauseTypeFilter;
      const matchText = !this.clauseFilter ||
        c.clause_text.toLowerCase().includes(this.clauseFilter.toLowerCase());
      return matchType && matchText;
    });
  }

  onClauseSelect(clause: Clause): void {
    this.selectedClause = clause;
    if (clause.page_number) {
      this.navigateToPage(clause.page_number);
    }
  }

  navigateToPage(page: number): void {
    if (!this.pdfDoc || page < 1 || page > this.totalPages) return;
    this.currentPage = page;
    this.renderPage(page);
  }

  private async renderPage(pageNum: number): Promise<void> {
    if (!this.pdfDoc) return;
    const page = await this.pdfDoc.getPage(pageNum);
    const canvas = this.pdfCanvas?.nativeElement;
    if (!canvas) return;

    const viewport = page.getViewport({ scale: 1.5 });
    canvas.height = viewport.height;
    canvas.width = viewport.width;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    if (this.renderTask) {
      this.renderTask.cancel();
    }
    this.renderTask = page.render({ canvasContext: ctx, viewport });
    await this.renderTask.promise;
  }
}
