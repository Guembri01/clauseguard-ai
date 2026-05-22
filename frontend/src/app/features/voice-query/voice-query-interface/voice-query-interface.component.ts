import {
  Component,
  OnInit,
  OnDestroy,
  ElementRef,
  ViewChild,
  AfterViewInit,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { combineLatest, Subject } from 'rxjs';
import { filter, take, takeUntil } from 'rxjs/operators';
import { ApiService } from '../../../core/services/api.service';
import { selectAllContracts } from '../../../store/contracts/contracts.selectors';
import * as ContractsActions from '../../../store/contracts/contracts.actions';
import { AppState } from '../../../store/app.state';

export interface Citation {
  clause_id: string;
  clause_type: string;
  excerpt: string;
  page_number?: number;
  relevance_score: number;
}

export interface QueryAnswer {
  answer: string;
  citations: Citation[];
  query: string;
  transcription?: string;
  voice_query_id?: string;
}

export interface QueryHistoryItem {
  id: string;
  transcription: string | null;
  answer: string | null;
  citations: Citation[] | null;
  created_at: string;
}

@Component({
  selector: 'app-voice-query-interface',
  templateUrl: './voice-query-interface.component.html',
  styleUrls: ['./voice-query-interface.component.scss'],
})
export class VoiceQueryInterfaceComponent implements OnInit, OnDestroy, AfterViewInit {
  @ViewChild('volumeCanvas') volumeCanvasRef!: ElementRef<HTMLCanvasElement>;

  contracts$ = this.store.select(selectAllContracts);
  selectedContractId = '';
  textQuery = '';
  private destroy$ = new Subject<void>();

  // Recording state
  isRecording = false;
  mediaRecorder: MediaRecorder | null = null;
  audioChunks: Blob[] = [];
  audioStream: MediaStream | null = null;
  analyser: AnalyserNode | null = null;
  animFrameId: number | null = null;
  micError = '';

  // Query state
  loading = false;
  currentAnswer: QueryAnswer | null = null;
  history: QueryHistoryItem[] = [];
  historyLoading = false;
  activeTab: 'query' | 'history' = 'query';

  constructor(
    private store: Store<AppState>,
    private api: ApiService,
    private route: ActivatedRoute,
  ) {}

  ngOnInit(): void {
    // Ensure contracts are loaded into the store
    this.contracts$.pipe(take(1)).subscribe((contracts) => {
      if (contracts.length === 0) {
        this.store.dispatch(ContractsActions.loadContracts({}));
      }
    });

    // Wait for both contracts to be available AND route params before setting selectedContractId.
    // This avoids the race condition where the mat-select value is set before the options list
    // has been populated, which would cause the dropdown to show the placeholder instead of
    // the selected contract name.
    combineLatest([
      this.contracts$.pipe(filter((contracts) => contracts.length > 0)),
      this.route.paramMap,
    ])
      .pipe(take(1), takeUntil(this.destroy$))
      .subscribe(([contracts, params]) => {
        const id = params.get('contractId');
        if (id && contracts.some((c) => c.id === id)) {
          this.selectedContractId = id;
          this.loadHistory();
        }
      });
  }

  ngAfterViewInit(): void {}

  ngOnDestroy(): void {
    this.destroy$.next();
    this.destroy$.complete();
    this.stopRecording();
    if (this.animFrameId !== null) cancelAnimationFrame(this.animFrameId);
    if (this.audioStream) this.audioStream.getTracks().forEach((t) => t.stop());
  }

  onContractChange(): void {
    this.currentAnswer = null;
    this.textQuery = '';
    if (this.selectedContractId) this.loadHistory();
  }

  loadHistory(): void {
    if (!this.selectedContractId) return;
    this.historyLoading = true;
    this.api
      .get<{ items: QueryHistoryItem[] }>(
        `/contracts/${this.selectedContractId}/query/history`,
      )
      .subscribe({
        next: ({ items }) => {
          this.history = items;
          this.historyLoading = false;
        },
        error: () => {
          this.historyLoading = false;
        },
      });
  }

  submitTextQuery(): void {
    if (!this.textQuery.trim() || !this.selectedContractId) return;
    this.loading = true;
    this.currentAnswer = null;

    this.api
      .post<QueryAnswer>(`/contracts/${this.selectedContractId}/query`, {
        query: this.textQuery.trim(),
      })
      .subscribe({
        next: (answer) => {
          this.currentAnswer = answer;
          this.loading = false;
          this.loadHistory();
        },
        error: () => {
          this.loading = false;
        },
      });
  }

  async startRecording(): Promise<void> {
    this.micError = '';
    try {
      this.audioStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      this.audioChunks = [];

      const audioContext = new AudioContext();
      const source = audioContext.createMediaStreamSource(this.audioStream);
      this.analyser = audioContext.createAnalyser();
      this.analyser.fftSize = 256;
      source.connect(this.analyser);

      this.mediaRecorder = new MediaRecorder(this.audioStream, {
        mimeType: 'audio/webm;codecs=opus',
      });

      this.mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) this.audioChunks.push(e.data);
      };

      this.mediaRecorder.onstop = () => this.processAudio();

      this.mediaRecorder.start(100);
      this.isRecording = true;
      this.drawVolumeMeter();
    } catch (err) {
      this.micError = 'Microphone access denied. Please allow microphone permissions.';
    }
  }

  stopRecording(): void {
    if (this.mediaRecorder && this.isRecording) {
      this.mediaRecorder.stop();
      this.isRecording = false;
    }
    if (this.audioStream) {
      this.audioStream.getTracks().forEach((t) => t.stop());
      this.audioStream = null;
    }
    if (this.animFrameId !== null) {
      cancelAnimationFrame(this.animFrameId);
      this.animFrameId = null;
    }
    this.clearCanvas();
  }

  private processAudio(): void {
    if (!this.audioChunks.length || !this.selectedContractId) return;
    this.loading = true;
    this.currentAnswer = null;

    const blob = new Blob(this.audioChunks, { type: 'audio/webm' });
    const formData = new FormData();
    formData.append('audio', blob, 'voice_query.webm');

    this.api
      .upload<QueryAnswer>(
        `/contracts/${this.selectedContractId}/query/voice`,
        formData,
      )
      .subscribe({
        next: (answer) => {
          this.currentAnswer = answer;
          this.loading = false;
          this.loadHistory();
        },
        error: () => {
          this.loading = false;
        },
      });
  }

  private drawVolumeMeter(): void {
    if (!this.analyser || !this.volumeCanvasRef) return;

    const canvas = this.volumeCanvasRef.nativeElement;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const bufferLength = this.analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const draw = () => {
      if (!this.isRecording) return;
      this.animFrameId = requestAnimationFrame(draw);

      this.analyser!.getByteFrequencyData(dataArray);

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const barWidth = (canvas.width / bufferLength) * 2.5;
      let x = 0;

      for (let i = 0; i < bufferLength; i++) {
        const barHeight = (dataArray[i] / 255) * canvas.height;
        const hue = 240 + (dataArray[i] / 255) * 60;
        ctx.fillStyle = `hsl(${hue}, 70%, 55%)`;
        ctx.fillRect(x, canvas.height - barHeight, barWidth, barHeight);
        x += barWidth + 1;
      }
    };

    draw();
  }

  private clearCanvas(): void {
    if (!this.volumeCanvasRef) return;
    const canvas = this.volumeCanvasRef.nativeElement;
    const ctx = canvas.getContext('2d');
    if (ctx) ctx.clearRect(0, 0, canvas.width, canvas.height);
  }

  getConfidenceColor(confidence: number): string {
    if (confidence >= 0.8) return 'text-green-600';
    if (confidence >= 0.6) return 'text-yellow-600';
    return 'text-red-500';
  }

  formatDate(dateStr: string): string {
    return new Date(dateStr).toLocaleString();
  }
}
