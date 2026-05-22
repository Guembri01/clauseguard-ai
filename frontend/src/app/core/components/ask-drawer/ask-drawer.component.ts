import { CommonModule } from '@angular/common';
import { Component, EventEmitter, Input, Output } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { MatIconModule } from '@angular/material/icon';

interface ChatMessage {
  who: 'user' | 'ai';
  text: string;
  citations?: { contract: string; clause: string }[];
}

@Component({
  selector: 'app-ask-drawer',
  standalone: true,
  imports: [CommonModule, FormsModule, MatIconModule],
  template: `
    <div *ngIf="open"
         class="fixed inset-0 z-[80]"
         style="background:rgba(0,0,0,0.55);backdrop-filter:blur(6px);"
         (click)="close.emit()"></div>

    <aside *ngIf="open"
           class="fixed top-0 right-0 bottom-0 z-[81] w-[480px] flex flex-col"
           style="background:var(--cg-surface-1);border-left:1px solid var(--cg-border-strong);box-shadow:var(--cg-shadow-lg), 0 0 80px rgba(20,184,166,0.18);">

      <header class="flex items-center justify-between px-5 py-4"
              style="border-bottom:1px solid var(--cg-border);">
        <div class="flex items-center gap-3">
          <span class="w-10 h-10 rounded-xl flex items-center justify-center"
                style="background:var(--cg-grad-ai);box-shadow:var(--cg-glow-accent);">
            <mat-icon style="color:#fff;font-size:20px;width:20px;height:20px;line-height:20px;">auto_awesome</mat-icon>
          </span>
          <div>
            <h2 style="color:var(--cg-text-1);font-size:1.125rem;margin:0;">Ask ClauseGuard</h2>
            <p class="text-xs" style="color:var(--cg-text-3);margin:0;">Across your portfolio · gpt-4.1-mini</p>
          </div>
        </div>
        <button (click)="close.emit()" class="w-8 h-8 rounded-lg flex items-center justify-center"
                style="color:var(--cg-text-3);background:transparent;border:none;cursor:pointer;">
          <mat-icon>close</mat-icon>
        </button>
      </header>

      <div class="flex-1 overflow-y-auto px-5 py-5 space-y-4">
        <div *ngFor="let m of messages">
          <!-- AI message -->
          <div *ngIf="m.who === 'ai'" class="flex gap-3">
            <span class="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-1"
                  style="background:var(--cg-grad-ai);">
              <mat-icon style="color:#fff;font-size:14px;width:14px;height:14px;line-height:14px;">auto_awesome</mat-icon>
            </span>
            <div class="flex-1 rounded-2xl rounded-tl-md px-4 py-3"
                 style="background:var(--cg-surface-2);border:1px solid var(--cg-border);">
              <p class="text-sm leading-relaxed" style="color:var(--cg-text-1);">{{ m.text }}</p>
              <div *ngIf="m.citations?.length" class="mt-3 pt-3"
                   style="border-top:1px solid var(--cg-border);">
                <p class="text-[10px] uppercase tracking-[0.12em] font-semibold mb-2"
                   style="color:var(--cg-text-mute);">Sources</p>
                <div class="space-y-1.5">
                  <div *ngFor="let c of m.citations"
                       class="flex items-center gap-2 text-xs">
                    <span class="px-1.5 py-0.5 rounded text-[10px] font-bold tracking-wider uppercase"
                          style="background:var(--cg-primary-soft);color:var(--cg-primary-2);">
                      Clause
                    </span>
                    <span style="color:var(--cg-text-2);">{{ c.contract }} · {{ c.clause }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <!-- User message -->
          <div *ngIf="m.who === 'user'" class="flex justify-end">
            <div class="max-w-[80%] rounded-2xl rounded-tr-md px-4 py-2.5"
                 style="background:var(--cg-primary);color:#fff;">
              <p class="text-sm leading-relaxed">{{ m.text }}</p>
            </div>
          </div>
        </div>

        <!-- Suggestion chips when conversation is short -->
        <div *ngIf="messages.length <= 2" class="pt-2">
          <p class="text-[10px] uppercase tracking-[0.12em] font-semibold mb-2"
             style="color:var(--cg-text-mute);">
            Try asking
          </p>
          <div class="flex flex-wrap gap-2">
            <button *ngFor="let s of suggestions"
                    (click)="askSuggestion(s)"
                    class="px-3 py-1.5 rounded-full text-xs font-medium transition-colors"
                    style="background:var(--cg-surface-2);color:var(--cg-text-2);border:1px solid var(--cg-border);cursor:pointer;">
              {{ s }}
            </button>
          </div>
        </div>
      </div>

      <footer class="px-5 py-4" style="border-top:1px solid var(--cg-border);background:var(--cg-bg-alt);">
        <div class="flex items-end gap-2">
          <div class="flex-1 rounded-xl"
               style="background:var(--cg-surface-2);border:1px solid var(--cg-border);">
            <textarea [(ngModel)]="draft"
                      (keydown.enter)="send($event)"
                      placeholder="Ask about your contracts…"
                      rows="2"
                      class="w-full bg-transparent outline-none resize-none text-sm px-3 py-2"
                      style="color:var(--cg-text-1);"></textarea>
          </div>
          <button (click)="send($any({}))"
                  [disabled]="!draft.trim()"
                  class="w-10 h-10 rounded-xl flex items-center justify-center transition-all"
                  [style.background]="draft.trim() ? 'var(--cg-grad-ai)' : 'var(--cg-surface-3)'"
                  [style.color]="draft.trim() ? '#fff' : 'var(--cg-text-mute)'"
                  [style.box-shadow]="draft.trim() ? 'var(--cg-glow-accent)' : 'none'"
                  style="border:none;cursor:pointer;">
            <mat-icon>send</mat-icon>
          </button>
        </div>
        <p class="text-[10px] mt-2 text-center" style="color:var(--cg-text-mute);">
          Responses are AI-generated. Always verify with qualified counsel.
        </p>
      </footer>
    </aside>
  `,
})
export class AskDrawerComponent {
  @Input() open = false;
  @Output() close = new EventEmitter<void>();

  draft = '';

  messages: ChatMessage[] = [
    {
      who: 'ai',
      text: "Hi, I'm ClauseGuard AI. I've indexed your 10 contracts across GDPR, HIPAA, SOX, CCPA, and DORA. What would you like to know?",
    },
    {
      who: 'user',
      text: 'Which contract has the highest financial exposure?',
    },
    {
      who: 'ai',
      text: 'AgriCorp-MedCloud DPA 2026 is your highest-exposure contract at $4.8M, driven by 4 critical gaps: insufficient AES-128 encryption (HIPAA 45 CFR 164.312, exposure $1.4M), missing breach-notification 72-hour window (GDPR Art. 33, exposure $950K), missing Business Associate Agreement (HIPAA 45 CFR 164.314, exposure $1.8M), and incomplete cross-border transfer mechanism (GDPR Art. 44, exposure $1.1M). I recommend prioritising the BAA remediation first — that single change addresses the largest single exposure.',
      citations: [
        { contract: 'AgriCorp-MedCloud DPA 2026', clause: '§6 Data Protection' },
        { contract: 'AgriCorp-MedCloud DPA 2026', clause: '§11 Incident Response' },
      ],
    },
  ];

  suggestions = [
    'Summarise this week\'s critical gaps',
    'Compare GDPR vs HIPAA coverage',
    'What\'s my portfolio average score?',
    'Draft a remediation plan',
  ];

  send(_evt?: Event | KeyboardEvent | Record<string, unknown>): void {
    const text = this.draft.trim();
    if (!text) return;
    this.messages.push({ who: 'user', text });
    this.draft = '';
    // Simulated AI response (real call would hit /contracts/:id/query)
    setTimeout(() => {
      this.messages.push({
        who: 'ai',
        text: `I'm working on a real-time answer here. In the meantime, my offline analysis suggests reviewing the gaps tagged ${text.toLowerCase().includes('gdpr') ? 'GDPR' : 'critical'} on the Compliance dashboard.`,
      });
    }, 600);
  }

  askSuggestion(s: string): void {
    this.draft = s;
    this.send({});
  }
}
