"""Support statistics (KPIs) for support staff and leadership.

All figures are calculated for tickets created in the selected period (7, 30 or 90
days), except the "right now" workload numbers, which describe the current queue.

* First response time - from ticket creation to the first staff reply.
* Resolution time - from creation to the moment the ticket became Resolved/Closed.
* "Within 24 hours" - share of answered / resolved tickets that met a 24-hour target.

Only support staff (Sales Manager, Head Manager, Security Manager, administrator)
can read these numbers. Staff are shown by name; customers are never identified.
"""

from datetime import timedelta
from statistics import median

from django.utils import timezone
from rest_framework import permissions
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SupportTicket, User

ALLOWED_PERIODS = (7, 30, 90)
TARGET_HOURS = 24
ACTIVE_STATUSES = (SupportTicket.STATUS_OPEN, SupportTicket.STATUS_IN_PROGRESS)
DONE_STATUSES = (SupportTicket.STATUS_RESOLVED, SupportTicket.STATUS_CLOSED)


class IsSupportStaff(permissions.BasePermission):
    message = 'Only support staff can view support statistics.'

    def has_permission(self, request, view):
        user = request.user
        return bool(
            getattr(user, 'is_authenticated', False)
            and (
                user.is_superuser
                or user.role in (
                    User.ROLE_MANAGER,
                    User.ROLE_HEAD_MANAGER,
                    User.ROLE_SECURITY_MANAGER,
                    User.ROLE_ADMIN,
                )
            )
        )


def _minutes(delta):
    return max(0.0, delta.total_seconds() / 60)


def _average(values):
    return round(sum(values) / len(values), 1) if values else None


def _median(values):
    return round(median(values), 1) if values else None


def _percent(part, whole):
    return round(part * 100 / whole, 1) if whole else None


def unanswered_active_tickets():
    """Open or in-progress tickets that nobody has replied to yet."""
    return SupportTicket.objects.filter(status__in=ACTIVE_STATUSES, response='').count()


def build_support_stats(days):
    now = timezone.now()
    since = now - timedelta(days=days)
    target = TARGET_HOURS * 60
    tickets = list(
        SupportTicket.objects.filter(created_at__gte=since)
        .select_related('handled_by')
        .only(
            'id', 'status', 'category', 'created_at', 'first_response_at', 'resolved_at',
            'handled_by__first_name', 'handled_by__last_name', 'handled_by__email',
        )
    )

    response_times = [
        _minutes(t.first_response_at - t.created_at) for t in tickets if t.first_response_at
    ]
    resolution_times = [
        _minutes(t.resolved_at - t.created_at)
        for t in tickets
        if t.resolved_at and t.status in DONE_STATUSES
    ]

    status_counts = {value: 0 for value, _ in SupportTicket.STATUS_CHOICES}
    for ticket in tickets:
        status_counts[ticket.status] = status_counts.get(ticket.status, 0) + 1

    categories = []
    for value, label in SupportTicket.CATEGORY_CHOICES:
        rows = [t for t in tickets if t.category == value]
        answered = [_minutes(t.first_response_at - t.created_at) for t in rows if t.first_response_at]
        categories.append({
            'category': value,
            'label': label,
            'created': len(rows),
            'active': sum(1 for t in rows if t.status in ACTIVE_STATUSES),
            'resolved': sum(1 for t in rows if t.status in DONE_STATUSES),
            'average_first_response_minutes': _average(answered),
        })
    categories.sort(key=lambda row: (-row['created'], row['label']))

    staff = {}
    for ticket in tickets:
        person = ticket.handled_by
        if person is None:
            continue
        row = staff.setdefault(person.id, {
            'name': f'{person.first_name} {person.last_name}'.strip() or person.email,
            'handled': 0,
            'resolved': 0,
            '_response_times': [],
        })
        row['handled'] += 1
        if ticket.status in DONE_STATUSES:
            row['resolved'] += 1
        if ticket.first_response_at:
            row['_response_times'].append(_minutes(ticket.first_response_at - ticket.created_at))
    staff_rows = []
    for row in staff.values():
        times = row.pop('_response_times')
        row['average_first_response_minutes'] = _average(times)
        staff_rows.append(row)
    staff_rows.sort(key=lambda row: (-row['handled'], row['name']))

    # Daily trend for the most recent 14 days of the period (keeps the chart readable).
    trend_days = min(days, 14)
    today = timezone.localdate()
    daily = []
    for offset in range(trend_days - 1, -1, -1):
        day = today - timedelta(days=offset)
        daily.append({
            'date': day.isoformat(),
            'created': sum(1 for t in tickets if timezone.localdate(t.created_at) == day),
            'resolved': sum(
                1 for t in tickets
                if t.resolved_at and t.status in DONE_STATUSES and timezone.localdate(t.resolved_at) == day
            ),
        })

    return {
        'period_days': days,
        'target_hours': TARGET_HOURS,
        'created': len(tickets),
        'by_status': status_counts,
        'active_now': SupportTicket.objects.filter(status__in=ACTIVE_STATUSES).count(),
        'unanswered_now': unanswered_active_tickets(),
        'answered': len(response_times),
        'resolved': len(resolution_times),
        'average_first_response_minutes': _average(response_times),
        'median_first_response_minutes': _median(response_times),
        'average_resolution_minutes': _average(resolution_times),
        'first_response_within_target_percent': _percent(
            sum(1 for minutes in response_times if minutes <= target), len(response_times),
        ),
        'resolved_within_target_percent': _percent(
            sum(1 for minutes in resolution_times if minutes <= target), len(resolution_times),
        ),
        'resolution_rate_percent': _percent(len(resolution_times), len(tickets)),
        'by_category': categories,
        'by_staff': staff_rows,
        'daily': daily,
    }


class SupportStatistics(APIView):
    permission_classes = [IsSupportStaff]

    def get(self, request):
        raw = request.query_params.get('days', '30')
        try:
            days = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValidationError({'days': 'Choose 7, 30, or 90 days.'}) from exc
        if days not in ALLOWED_PERIODS:
            raise ValidationError({'days': 'Choose 7, 30, or 90 days.'})
        return Response(build_support_stats(days))
