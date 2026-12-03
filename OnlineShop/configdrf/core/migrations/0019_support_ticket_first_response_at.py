from django.db import migrations, models
from django.db.models import F


def backfill_first_response_at(apps, schema_editor):
    SupportTicket = apps.get_model('core', 'SupportTicket')
    SupportTicket.objects.using(schema_editor.connection.alias).filter(
        response__gt='',
        first_response_at__isnull=True,
    ).update(first_response_at=F('updated_at'))


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0018_accountant_role_and_review_moderation'),
    ]

    operations = [
        migrations.AddField(
            model_name='supportticket',
            name='first_response_at',
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
        migrations.RunPython(backfill_first_response_at, migrations.RunPython.noop),
    ]
