import { Component } from '@angular/core';
import { Router } from '@angular/router';

interface JurisdictionCard {
  code: string;
  name: string;
  region: string;
  description: string;
  selected: boolean;
}

interface TourCard {
  icon: string;
  title: string;
  description: string;
  gradient: string;
}

@Component({
  selector: 'app-onboarding',
  templateUrl: './onboarding.component.html',
})
export class OnboardingComponent {
  step = 1;
  total = 3;

  jurisdictions: JurisdictionCard[] = [
    { code: 'GDPR',  name: 'GDPR',      region: 'EU',     description: 'General Data Protection Regulation', selected: true },
    { code: 'HIPAA', name: 'HIPAA',     region: 'US',     description: 'Health Insurance Portability & Accountability Act', selected: true },
    { code: 'SOX',   name: 'SOX',       region: 'US',     description: 'Sarbanes-Oxley Act', selected: false },
    { code: 'CCPA',  name: 'CCPA',      region: 'US-CA',  description: 'California Consumer Privacy Act', selected: false },
    { code: 'DORA',  name: 'DORA',      region: 'EU',     description: 'Digital Operational Resilience Act', selected: true },
    { code: 'ISO27001', name: 'ISO 27001', region: 'Global', description: 'Information Security Management Standard', selected: false },
  ];

  tour: TourCard[] = [
    {
      icon: 'auto_awesome',
      title: 'AI compliance analysis',
      description: 'GPT-4 reviews every clause against the jurisdictions you select, flagging gaps with severity + estimated $ exposure.',
      gradient: 'linear-gradient(135deg, #6366F1, #14B8A6)',
    },
    {
      icon: 'edit_document',
      title: 'AI-drafted redlines',
      description: 'For every detected gap, ClauseGuard suggests a compliant replacement clause you can copy into your revision.',
      gradient: 'linear-gradient(135deg, #F43F5E, #FB923C)',
    },
    {
      icon: 'mic',
      title: 'Voice + text Q&A',
      description: 'Ask natural-language questions across your portfolio and get cited answers grounded in your actual clauses.',
      gradient: 'linear-gradient(135deg, #14B8A6, #06B6D4)',
    },
    {
      icon: 'view_kanban',
      title: 'Remediation kanban',
      description: 'Drag gaps through Open → In Progress → In Review → Done. Track team accountability + business risk.',
      gradient: 'linear-gradient(135deg, #F59E0B, #EAB308)',
    },
  ];

  constructor(private router: Router) {}

  next(): void {
    if (this.step < this.total) this.step++;
    else this.finish();
  }
  back(): void { if (this.step > 1) this.step--; }
  skip(): void { this.finish(); }
  finish(): void { this.router.navigate(['/home']); }

  toggle(j: JurisdictionCard): void { j.selected = !j.selected; }

  get selectedCount(): number { return this.jurisdictions.filter((j) => j.selected).length; }
}
