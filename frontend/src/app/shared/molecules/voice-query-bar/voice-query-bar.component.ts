import { Component, Output, EventEmitter } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { MatInputModule } from '@angular/material/input';
import { MatFormFieldModule } from '@angular/material/form-field';
import { VoicePulseComponent } from '../../atoms/voice-pulse/voice-pulse.component';
import { AppButtonComponent } from '../../atoms/app-button/app-button.component';

/** VoiceQueryBarComponent — input bar for text or voice queries. */
@Component({
  selector: 'app-voice-query-bar',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    MatInputModule,
    MatFormFieldModule,
    VoicePulseComponent,
    AppButtonComponent,
  ],
  template: `
    <div class="flex items-center gap-3 p-3 bg-white rounded-xl border border-slate-200 shadow-sm">
      <mat-form-field class="flex-1" appearance="outline" subscriptSizing="dynamic">
        <input
          matInput
          [(ngModel)]="queryText"
          placeholder="Ask a question about this contract..."
          (keydown.enter)="submitText()"
        />
      </mat-form-field>
      <app-voice-pulse
        [isRecording]="isRecording"
        (toggle)="toggleRecording()"
      ></app-voice-pulse>
      <app-button variant="primary" (clicked)="submitText()" [disabled]="!queryText.trim()">
        Ask
      </app-button>
    </div>
  `,
})
export class VoiceQueryBarComponent {
  queryText = '';
  isRecording = false;

  @Output() textQuery = new EventEmitter<string>();
  @Output() audioBlob = new EventEmitter<Blob>();

  private mediaRecorder?: MediaRecorder;
  private audioChunks: BlobEvent['data'][] = [];

  submitText(): void {
    if (this.queryText.trim()) {
      this.textQuery.emit(this.queryText.trim());
      this.queryText = '';
    }
  }

  async toggleRecording(): Promise<void> {
    if (this.isRecording) {
      this.mediaRecorder?.stop();
      this.isRecording = false;
    } else {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        this.audioChunks = [];
        this.mediaRecorder = new MediaRecorder(stream);
        this.mediaRecorder.ondataavailable = (e) => this.audioChunks.push(e.data);
        this.mediaRecorder.onstop = () => {
          const blob = new Blob(this.audioChunks, { type: 'audio/webm' });
          this.audioBlob.emit(blob);
          stream.getTracks().forEach((t) => t.stop());
        };
        this.mediaRecorder.start();
        this.isRecording = true;
      } catch (err) {
        console.error('Microphone access denied', err);
      }
    }
  }
}
