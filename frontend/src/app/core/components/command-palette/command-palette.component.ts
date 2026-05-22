import { CommonModule } from '@angular/common';
import { Component, EventEmitter, HostListener, Input, OnInit, Output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';

interface PaletteItem {
  label: string;
  hint?: string;
  icon: string;
  route?: string;
  category: 'nav' | 'action' | 'ai';
  keywords?: string[];
}

@Component({
  selector: 'app-command-palette',
  standalone: true,
  imports: [CommonModule, FormsModule, MatIconModule],
  template: `
    <div *ngIf="open" class="fixed inset-0 z-[100] flex items-start justify-center pt-24"
         style="background:rgba(0,0,0,0.6);backdrop-filter:blur(8px);"
         (click)="close.emit()">
      <div class="w-full max-w-2xl rounded-2xl overflow-hidden"
           style="background:var(--cg-surface-1);border:1px solid var(--cg-border-strong);box-shadow:var(--cg-shadow-lg), 0 0 80px rgba(99,102,241,0.25);"
           (click)="$event.stopPropagation()">

        <div class="flex items-center gap-3 px-5 py-4"
             style="border-bottom:1px solid var(--cg-border);">
          <mat-icon style="color:var(--cg-accent-2);">auto_awesome</mat-icon>
          <input type="text"
                 [(ngModel)]="query"
                 (input)="filter()"
                 placeholder="Type a command, search a contract, or ask the AI…"
                 class="flex-1 bg-transparent outline-none text-base"
                 style="color:var(--cg-text-1);"
                 autofocus />
          <kbd class="text-[10px] font-semibold px-1.5 py-0.5 rounded"
               style="background:var(--cg-bg-alt);border:1px solid var(--cg-border-strong);color:var(--cg-text-3);font-family:var(--cg-font-mono);">
            ESC
          </kbd>
        </div>

        <div class="max-h-[420px] overflow-y-auto py-2">
          <!-- Nav -->
          <p class="text-[10px] uppercase tracking-[0.12em] font-semibold px-5 pt-3 pb-1"
             style="color:var(--cg-text-mute);">Navigation</p>
          <button *ngFor="let item of filtered('nav'); let i = index"
                  (click)="run(item)"
                  class="w-full flex items-center gap-3 px-5 py-2.5 text-left transition-colors"
                  [style.background]="selectedIndex === paletteIndex(item) ? 'var(--cg-surface-3)' : 'transparent'"
                  (mouseenter)="selectedIndex = paletteIndex(item)">
            <mat-icon style="font-size:18px;width:18px;height:18px;line-height:18px;color:var(--cg-text-3);">
              {{ item.icon }}
            </mat-icon>
            <span class="text-sm" style="color:var(--cg-text-1);">{{ item.label }}</span>
            <span *ngIf="item.hint" class="text-xs ml-auto" style="color:var(--cg-text-mute);">{{ item.hint }}</span>
          </button>

          <p class="text-[10px] uppercase tracking-[0.12em] font-semibold px-5 pt-3 pb-1"
             style="color:var(--cg-text-mute);">Actions</p>
          <button *ngFor="let item of filtered('action'); let i = index"
                  (click)="run(item)"
                  class="w-full flex items-center gap-3 px-5 py-2.5 text-left transition-colors"
                  (mouseenter)="selectedIndex = paletteIndex(item)">
            <mat-icon style="font-size:18px;width:18px;height:18px;line-height:18px;color:var(--cg-primary-2);">
              {{ item.icon }}
            </mat-icon>
            <span class="text-sm" style="color:var(--cg-text-1);">{{ item.label }}</span>
            <span *ngIf="item.hint" class="text-xs ml-auto" style="color:var(--cg-text-mute);">{{ item.hint }}</span>
          </button>

          <p class="text-[10px] uppercase tracking-[0.12em] font-semibold px-5 pt-3 pb-1"
             style="color:var(--cg-text-mute);">Ask ClauseGuard</p>
          <button *ngFor="let item of filtered('ai'); let i = index"
                  (click)="run(item)"
                  class="w-full flex items-center gap-3 px-5 py-2.5 text-left transition-colors group"
                  (mouseenter)="selectedIndex = paletteIndex(item)">
            <mat-icon style="font-size:18px;width:18px;height:18px;line-height:18px;color:var(--cg-accent-2);">
              {{ item.icon }}
            </mat-icon>
            <span class="text-sm" style="color:var(--cg-text-1);">{{ item.label }}</span>
            <span class="text-[10px] ml-auto px-2 py-0.5 rounded-full font-semibold"
                  style="background:var(--cg-accent-soft);color:var(--cg-accent-2);">AI</span>
          </button>
        </div>

        <div class="flex items-center justify-between px-5 py-3"
             style="border-top:1px solid var(--cg-border);background:var(--cg-bg-alt);">
          <div class="flex items-center gap-4 text-[11px]" style="color:var(--cg-text-mute);">
            <span class="flex items-center gap-1">
              <kbd class="px-1 py-0.5 rounded" style="background:var(--cg-surface-2);border:1px solid var(--cg-border);font-family:var(--cg-font-mono);">↑↓</kbd>
              navigate
            </span>
            <span class="flex items-center gap-1">
              <kbd class="px-1 py-0.5 rounded" style="background:var(--cg-surface-2);border:1px solid var(--cg-border);font-family:var(--cg-font-mono);">↵</kbd>
              select
            </span>
          </div>
          <span class="text-[11px]" style="color:var(--cg-text-mute);">
            Powered by ClauseGuard AI
          </span>
        </div>
      </div>
    </div>
  `,
})
export class CommandPaletteComponent implements OnInit {
  @Input() open = false;
  @Output() close = new EventEmitter<void>();

  query = '';
  selectedIndex = 0;

  items: PaletteItem[] = [
    { label: 'Home', icon: 'dashboard', route: '/home', category: 'nav', hint: 'Portfolio overview' },
    { label: 'Contracts', icon: 'description', route: '/contracts', category: 'nav', hint: 'Browse all contracts' },
    { label: 'Compliance', icon: 'policy', route: '/compliance', category: 'nav', hint: 'Gap analysis & remediation' },
    { label: 'Voice Query', icon: 'mic', route: '/voice', category: 'nav', hint: 'Ask natural-language questions' },
    { label: 'Analytics', icon: 'analytics', route: '/analytics', category: 'nav', hint: 'Trends & heatmaps' },
    { label: 'Billing', icon: 'payment', route: '/billing', category: 'nav', hint: 'Plan & usage' },
    { label: 'Admin', icon: 'admin_panel_settings', route: '/admin', category: 'nav', hint: 'Org administration' },

    { label: 'Upload new contract', icon: 'upload_file', route: '/contracts/upload', category: 'action' },
    { label: 'Open remediation board', icon: 'view_kanban', route: '/compliance/kanban', category: 'action' },
    { label: 'Open settings', icon: 'settings', route: '/settings', category: 'action' },
    { label: 'Run new analysis', icon: 'play_circle', route: '/contracts', category: 'action' },

    { label: 'Which contracts have the highest exposure?', icon: 'auto_awesome', category: 'ai' },
    { label: 'Summarise the top 3 critical gaps this week', icon: 'auto_awesome', category: 'ai' },
    { label: 'Draft remediation tasks for the GDPR gaps', icon: 'auto_awesome', category: 'ai' },
  ];

  visibleItems: PaletteItem[] = [];

  ngOnInit(): void {
    this.visibleItems = [...this.items];
  }

  filter(): void {
    if (!this.query.trim()) {
      this.visibleItems = [...this.items];
      return;
    }
    const q = this.query.toLowerCase();
    this.visibleItems = this.items.filter(
      (i) =>
        i.label.toLowerCase().includes(q) ||
        (i.hint && i.hint.toLowerCase().includes(q)) ||
        (i.keywords && i.keywords.some((k) => k.toLowerCase().includes(q))),
    );
    this.selectedIndex = 0;
  }

  filtered(category: 'nav' | 'action' | 'ai'): PaletteItem[] {
    return this.visibleItems.filter((i) => i.category === category);
  }

  paletteIndex(item: PaletteItem): number {
    return this.visibleItems.indexOf(item);
  }

  run(item: PaletteItem): void {
    if (item.route) this.router.navigate([item.route]);
    this.close.emit();
  }

  constructor(private router: Router) {}

  @HostListener('document:keydown.escape')
  onEsc(): void {
    if (this.open) this.close.emit();
  }
}
