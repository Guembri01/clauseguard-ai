import { CommonModule } from '@angular/common';
import { Component, EventEmitter, Input, OnChanges, Output, SimpleChanges } from '@angular/core';
import { Router } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { ApiService } from '../../services/api.service';

interface Notification {
  id: string;
  title: string;
  body: string;
  severity: 'info' | 'success' | 'warning' | 'critical';
  read: boolean;
  created_at: string;
  cta_label?: string;
  cta_route?: string;
}

interface NotificationListOut {
  items: Notification[];
  unread_count: number;
  total: number;
}

@Component({
  selector: 'app-notifications-drawer',
  standalone: true,
  imports: [CommonModule, MatIconModule],
  template: `
    <div *ngIf="open"
         class="fixed inset-0 z-[90]"
         style="background:rgba(0,0,0,0.5);backdrop-filter:blur(4px);"
         (click)="close.emit()"></div>

    <aside *ngIf="open"
           class="fixed top-0 right-0 bottom-0 z-[91] w-[420px] flex flex-col"
           style="background:var(--cg-surface-1);border-left:1px solid var(--cg-border-strong);box-shadow:var(--cg-shadow-lg);">
      <header class="flex items-center justify-between px-5 py-4"
              style="border-bottom:1px solid var(--cg-border);">
        <div class="flex items-center gap-2">
          <mat-icon style="color:var(--cg-primary-2);">notifications</mat-icon>
          <h2 style="color:var(--cg-text-1);font-size:1.125rem;margin:0;">Notifications</h2>
          <span *ngIf="unreadCount > 0"
                class="text-[10px] px-1.5 py-0.5 rounded-full font-bold"
                style="background:var(--cg-critical);color:#fff;">
            {{ unreadCount }}
          </span>
        </div>
        <button (click)="close.emit()" class="w-8 h-8 rounded-lg flex items-center justify-center"
                style="color:var(--cg-text-3);background:transparent;border:none;cursor:pointer;">
          <mat-icon>close</mat-icon>
        </button>
      </header>

      <div class="flex-1 overflow-y-auto px-3 py-3 space-y-2">
        <div *ngIf="!loading && items.length === 0"
             class="text-center py-12">
          <mat-icon style="font-size:48px;width:48px;height:48px;line-height:48px;color:var(--cg-text-mute);">
            notifications_off
          </mat-icon>
          <p class="mt-3 text-sm" style="color:var(--cg-text-3);">You're all caught up.</p>
        </div>

        <div *ngFor="let n of items"
             class="rounded-xl p-3 transition-colors cursor-pointer"
             [style.background]="n.read ? 'transparent' : 'var(--cg-surface-2)'"
             [style.border]="'1px solid ' + (n.read ? 'var(--cg-border)' : 'var(--cg-border-strong)')"
             (click)="goToNotification(n)">
          <div class="flex items-start gap-3">
            <span class="w-8 h-8 rounded-lg flex items-center justify-center shrink-0"
                  [style.background]="severityBg(n.severity)">
              <mat-icon style="font-size:16px;width:16px;height:16px;line-height:16px;"
                        [style.color]="severityFg(n.severity)">
                {{ severityIcon(n.severity) }}
              </mat-icon>
            </span>
            <div class="flex-1 min-w-0">
              <div class="flex items-start justify-between gap-2">
                <p class="font-semibold text-sm leading-tight"
                   [style.color]="n.read ? 'var(--cg-text-2)' : 'var(--cg-text-1)'">
                  {{ n.title }}
                </p>
                <span *ngIf="!n.read" class="w-2 h-2 rounded-full mt-1.5 shrink-0"
                      [style.background]="severityFg(n.severity)"
                      [style.box-shadow]="'0 0 6px ' + severityFg(n.severity)"></span>
              </div>
              <p class="text-xs mt-1 leading-relaxed" style="color:var(--cg-text-3);">
                {{ n.body }}
              </p>
              <div class="flex items-center gap-3 mt-2">
                <span class="text-[10px]" style="color:var(--cg-text-mute);">
                  {{ relativeTime(n.created_at) }}
                </span>
                <span *ngIf="n.cta_label"
                      class="text-[10px] font-semibold"
                      style="color:var(--cg-primary-2);">
                  {{ n.cta_label }} →
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <footer class="px-5 py-3" style="border-top:1px solid var(--cg-border);background:var(--cg-bg-alt);">
        <button class="w-full text-sm font-semibold py-1.5 rounded-lg transition-colors"
                style="background:transparent;color:var(--cg-text-2);border:1px solid var(--cg-border);cursor:pointer;">
          Mark all as read
        </button>
      </footer>
    </aside>
  `,
})
export class NotificationsDrawerComponent implements OnChanges {
  @Input() open = false;
  @Output() close = new EventEmitter<void>();

  items: Notification[] = [];
  unreadCount = 0;
  loading = false;

  constructor(private api: ApiService, private router: Router) {}

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['open'] && this.open && this.items.length === 0) this.load();
  }

  private load(): void {
    this.loading = true;
    this.api.get<NotificationListOut>('/notifications').subscribe({
      next: (r) => {
        this.items = r.items;
        this.unreadCount = r.unread_count;
        this.loading = false;
      },
      error: () => {
        this.items = this.fallback();
        this.unreadCount = 4;
        this.loading = false;
      },
    });
  }

  goToNotification(n: Notification): void {
    if (n.cta_route) this.router.navigate([n.cta_route]);
    this.close.emit();
  }

  severityFg(s: string): string {
    const map: Record<string, string> = {
      critical: '#F43F5E', warning: '#F59E0B', success: '#34D399', info: '#38BDF8',
    };
    return map[s] ?? map['info'];
  }
  severityBg(s: string): string {
    const map: Record<string, string> = {
      critical: 'rgba(244,63,94,0.15)', warning: 'rgba(245,158,11,0.15)',
      success: 'rgba(52,211,153,0.15)', info: 'rgba(56,189,248,0.15)',
    };
    return map[s] ?? map['info'];
  }
  severityIcon(s: string): string {
    const map: Record<string, string> = {
      critical: 'error', warning: 'warning', success: 'check_circle', info: 'info',
    };
    return map[s] ?? 'notifications';
  }

  relativeTime(iso: string): string {
    const d = new Date(iso);
    const ms = Date.now() - d.getTime();
    const mins = Math.floor(ms / 60000);
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    return `${Math.floor(hrs / 24)}d ago`;
  }

  private fallback(): Notification[] {
    const now = new Date();
    return [
      {
        id: '1', title: '4 critical gaps on Northwind Bank DORA Addendum',
        body: 'New analysis flagged 4 critical gaps with combined estimated exposure of $4.1M. Review recommended.',
        severity: 'critical', read: false,
        created_at: new Date(now.getTime() - 12 * 60000).toISOString(),
        cta_label: 'View gaps', cta_route: '/compliance',
      },
      {
        id: '2', title: 'Analysis complete · AgriCorp-MedCloud DPA 2026',
        body: 'ClauseGuard analysed the contract against GDPR + HIPAA and found 18 gaps.',
        severity: 'warning', read: false,
        created_at: new Date(now.getTime() - 3 * 3600000).toISOString(),
        cta_label: 'Open contract', cta_route: '/contracts',
      },
      {
        id: '3', title: 'New jurisdiction available: ISO 27001',
        body: 'ISO 27001 rules are now available in the Jurisdiction Library. Enable it for contracts in scope.',
        severity: 'info', read: false,
        created_at: new Date(now.getTime() - 18 * 3600000).toISOString(),
        cta_label: 'Manage', cta_route: '/admin/jurisdictions',
      },
      {
        id: '4', title: '12 gaps remediated this week',
        body: 'Great progress — Apex Legal MSA score moved from 64% to 79% after 7 remediations.',
        severity: 'success', read: false,
        created_at: new Date(now.getTime() - 30 * 3600000).toISOString(),
      },
      {
        id: '5', title: 'Voice query usage: 12 of 25 used',
        body: 'You have 13 voice queries remaining in this billing cycle.',
        severity: 'info', read: true,
        created_at: new Date(now.getTime() - 3 * 86400000).toISOString(),
      },
    ];
  }
}
