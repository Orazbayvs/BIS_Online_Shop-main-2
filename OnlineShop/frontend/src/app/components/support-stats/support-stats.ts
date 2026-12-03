import { CommonModule } from '@angular/common';
import { Component, OnInit } from '@angular/core';
import { SupportStatistics } from '../../models/api.models';
import { TranslatePipe } from '../../pipes/translate.pipe';
import { ApiService } from '../../services/api.service';
import { LanguageService } from '../../services/language.service';
import { apiErrorMessage } from '../../utils/http';

/** Support team KPIs: speed of first reply, speed of resolution, workload by category and staff. */
@Component({
  selector: 'app-support-stats',
  standalone: true,
  imports: [CommonModule, TranslatePipe],
  template: `
    <section class="stats" aria-labelledby="support-stats-title">
      <header class="stats-head">
        <div>
          <h2 id="support-stats-title">{{ "Support statistics" | translate }}</h2>
          <p>{{ "How quickly the team replies to and resolves customer requests." | translate }}</p>
        </div>
        <div class="periods" role="group" [attr.aria-label]='"Statistics period" | translate'>
          <button *ngFor="let option of periods" type="button" [class.active]="days === option" (click)="load(option)" [attr.aria-pressed]="days === option">
            {{ option }} {{ "days" | translate }}
          </button>
        </div>
      </header>

      <p *ngIf="error" class="ws-message error" role="alert">{{ error }}</p>
      <p *ngIf="loading && !stats" class="muted">{{ "Loading statistics…" | translate }}</p>

      <ng-container *ngIf="stats as s">
        <div class="kpi-grid">
          <article class="kpi accent">
            <span>{{ "Average first response" | translate }}</span>
            <strong>{{ duration(s.average_first_response_minutes) }}</strong>
            <small>{{ "Median" | translate }}: {{ duration(s.median_first_response_minutes) }}</small>
          </article>
          <article class="kpi">
            <span>{{ "Average resolution time" | translate }}</span>
            <strong>{{ duration(s.average_resolution_minutes) }}</strong>
            <small>{{ s.resolved }} {{ "resolved" | translate }}</small>
          </article>
          <article class="kpi">
            <span>{{ "Replied within 24 hours" | translate }}</span>
            <strong>{{ percent(s.first_response_within_target_percent) }}</strong>
            <small>{{ s.answered }} {{ "answered" | translate }}</small>
          </article>
          <article class="kpi">
            <span>{{ "Resolved within 24 hours" | translate }}</span>
            <strong>{{ percent(s.resolved_within_target_percent) }}</strong>
            <small>{{ "Resolution rate" | translate }}: {{ percent(s.resolution_rate_percent) }}</small>
          </article>
          <article class="kpi" [class.warn]="s.unanswered_now > 0">
            <span>{{ "Waiting for a reply now" | translate }}</span>
            <strong>{{ s.unanswered_now }}</strong>
            <small>{{ s.active_now }} {{ "active requests" | translate }}</small>
          </article>
          <article class="kpi">
            <span>{{ "New requests" | translate }}</span>
            <strong>{{ s.created }}</strong>
            <small>{{ "in the last" | translate }} {{ s.period_days }} {{ "days" | translate }}</small>
          </article>
        </div>

        <div class="ws-grid">
          <article class="ws-card">
            <h3>{{ "Requests per day" | translate }}</h3>
            <div class="legend"><span class="dot created"></span>{{ "New" | translate }} <span class="dot resolved"></span>{{ "Resolved" | translate }}</div>
            <div class="chart" role="img" [attr.aria-label]='"Requests per day" | translate'>
              <div *ngFor="let day of s.daily" class="day" [title]="day.date + ': ' + day.created + ' / ' + day.resolved">
                <div class="bars">
                  <span class="bar created" [style.height.%]="barHeight(day.created)"></span>
                  <span class="bar resolved" [style.height.%]="barHeight(day.resolved)"></span>
                </div>
                <small>{{ day.date | date:'dd.MM' }}</small>
              </div>
            </div>
          </article>

          <article class="ws-card">
            <h3>{{ "By category" | translate }}</h3>
            <table class="ws-table">
              <thead><tr><th>{{ "Category" | translate }}</th><th class="num">{{ "New" | translate }}</th><th class="num">{{ "Active" | translate }}</th><th class="num">{{ "Resolved" | translate }}</th><th class="num">{{ "First response" | translate }}</th></tr></thead>
              <tbody>
                <tr *ngFor="let row of s.by_category">
                  <td>{{ row.label | translate }}</td><td class="num">{{ row.created }}</td><td class="num">{{ row.active }}</td>
                  <td class="num">{{ row.resolved }}</td><td class="num">{{ duration(row.average_first_response_minutes) }}</td>
                </tr>
              </tbody>
            </table>
          </article>
        </div>

        <article class="ws-card">
          <h3>{{ "Team workload" | translate }}</h3>
          <p *ngIf="!s.by_staff.length" class="muted">{{ "No requests have been handled in this period yet." | translate }}</p>
          <table *ngIf="s.by_staff.length" class="ws-table">
            <thead><tr><th>{{ "Staff member" | translate }}</th><th class="num">{{ "Handled" | translate }}</th><th class="num">{{ "Resolved" | translate }}</th><th class="num">{{ "Average first response" | translate }}</th></tr></thead>
            <tbody>
              <tr *ngFor="let row of s.by_staff">
                <td>{{ row.name }}</td><td class="num">{{ row.handled }}</td><td class="num">{{ row.resolved }}</td>
                <td class="num">{{ duration(row.average_first_response_minutes) }}</td>
              </tr>
            </tbody>
          </table>
        </article>
      </ng-container>
    </section>
  `,
  styles: [`
    .stats { margin-top: 26px; padding: 0; }
    .stats-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 14px; margin-bottom: 16px; }
    .stats-head h2 { color: var(--secondary); font-size: 1.35rem; }
    .stats-head p, .muted { color: var(--text-light); font-size: .9rem; }
    .periods { display: flex; gap: 6px; }
    .periods button { padding: 7px 13px; border: 1px solid var(--border); border-radius: 999px; background: #fff; color: var(--text-light); font: inherit; font-size: .85rem; font-weight: 700; cursor: pointer; }
    .periods button.active { background: var(--primary); border-color: var(--primary); color: #fff; }
    .kpi.warn { border-color: #fcd34d; background: #fffbeb; }
    h3 { color: var(--secondary); font-size: 1rem; margin-bottom: 10px; }
    .legend { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; color: var(--text-light); font-size: .8rem; }
    .dot { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-left: 6px; }
    .dot.created, .bar.created { background: var(--primary); }
    .dot.resolved, .bar.resolved { background: #22c55e; }
    .chart { display: flex; align-items: flex-end; gap: 4px; height: 170px; padding-top: 6px; }
    .day { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 4px; height: 100%; min-width: 0; }
    .bars { flex: 1; width: 100%; display: flex; align-items: flex-end; justify-content: center; gap: 2px; border-bottom: 1px solid var(--border); }
    .bar { width: 40%; max-width: 12px; min-height: 2px; border-radius: 3px 3px 0 0; }
    .day small { color: var(--text-light); font-size: .62rem; white-space: nowrap; }
  `],
})
export class SupportStatsComponent implements OnInit {
  stats: SupportStatistics | null = null;
  days = 30;
  loading = false;
  error = '';
  readonly periods = [7, 30, 90];

  constructor(private readonly api: ApiService, private readonly language: LanguageService) {}

  ngOnInit(): void {
    this.load(this.days);
  }

  load(days: number): void {
    this.days = days;
    this.loading = true;
    this.error = '';
    this.api.getSupportStatistics(days).subscribe({
      next: stats => {
        this.stats = stats;
        this.loading = false;
      },
      error: error => {
        this.loading = false;
        this.error = apiErrorMessage(error, this.language.translate('Could not load support statistics.'));
      },
    });
  }

  /** 45 → "45 min", 150 → "2 h 30 min", 3000 → "2 d 2 h" in the selected language. */
  duration(minutes: number | null | undefined): string {
    if (minutes === null || minutes === undefined || !Number.isFinite(minutes)) return '—';
    const units = {
      en: { d: 'd', h: 'h', m: 'min' },
      ru: { d: 'д', h: 'ч', m: 'мин' },
      kk: { d: 'к', h: 'сағ', m: 'мин' },
    }[this.language.language()];
    const total = Math.round(minutes);
    if (total < 60) return `${total} ${units.m}`;
    const days = Math.floor(total / 1440);
    const hours = Math.floor((total % 1440) / 60);
    const mins = total % 60;
    if (days) return hours ? `${days} ${units.d} ${hours} ${units.h}` : `${days} ${units.d}`;
    return mins ? `${hours} ${units.h} ${mins} ${units.m}` : `${hours} ${units.h}`;
  }

  percent(value: number | null | undefined): string {
    return value === null || value === undefined ? '—' : `${Math.round(value)}%`;
  }

  barHeight(value: number): number {
    const max = Math.max(1, ...(this.stats?.daily ?? []).flatMap(day => [day.created, day.resolved]));
    return Math.round((value / max) * 100);
  }
}
