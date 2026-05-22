import { Component, Input, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';

/**
 * VoicePulseComponent — animated microphone button with pulse ring animation.
 *
 * Shows a recording indicator with CSS pulse animation when active.
 */
@Component({
  selector: 'app-voice-pulse',
  standalone: true,
  imports: [CommonModule],
  template: `
    <button
      type="button"
      class="relative flex items-center justify-center w-14 h-14 rounded-full focus:outline-none focus:ring-4 focus:ring-offset-2 transition-all duration-200"
      [class.bg-red-500]="isRecording"
      [class.hover:bg-red-600]="isRecording"
      [class.focus:ring-red-300]="isRecording"
      [class.bg-indigo-600]="!isRecording"
      [class.hover:bg-indigo-700]="!isRecording"
      [class.focus:ring-indigo-300]="!isRecording"
      (click)="toggle.emit()"
      [attr.aria-label]="isRecording ? 'Stop recording' : 'Start recording'"
    >
      <!-- Pulse rings when recording -->
      <span *ngIf="isRecording" class="absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75 animate-ping"></span>

      <!-- Microphone icon -->
      <svg class="w-6 h-6 text-white relative z-10" fill="none" viewBox="0 0 24 24" stroke="currentColor">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
          d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
      </svg>
    </button>
  `,
})
export class VoicePulseComponent {
  /** Whether the recording is currently active. */
  @Input() isRecording: boolean = false;

  /** Emits when the button is clicked to toggle recording. */
  @Output() toggle = new EventEmitter<void>();
}
