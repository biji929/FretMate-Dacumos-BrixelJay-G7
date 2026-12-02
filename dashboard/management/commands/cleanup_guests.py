from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from django.utils import timezone


User = get_user_model()


class Command(BaseCommand):
    help = (
        "Purge abandoned guest_* user accounts older than the configured retention period "
        "(resolves PD2 ISS-02)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Delete guest_* accounts older than this many days (default: 7). Use 0 to match all guest accounts.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show how many guest accounts would be deleted without deleting them.',
        )

    def handle(self, *args, **options):
        days = options['days']
        if days < 0:
            self.stderr.write(self.style.ERROR('--days must be 0 or a positive integer.'))
            return

        queryset = User.objects.filter(
            username__startswith='guest_',
            is_staff=False,
            is_superuser=False,
        )

        if days > 0:
            cutoff = timezone.now() - timedelta(days=days)
            queryset = queryset.filter(
                date_joined__lt=cutoff
            ).filter(
                Q(last_login__isnull=True) | Q(last_login__lt=cutoff)
            )

        count = queryset.count()

        if options['dry_run']:
            self.stdout.write(
                self.style.WARNING(f'[DRY RUN] {count} abandoned guest account(s) matched (older than {days} day(s)).')
            )
            return

        with transaction.atomic():
            queryset.delete()

        self.stdout.write(
            self.style.SUCCESS(f'Successfully purged {count} abandoned guest account(s) (older than {days} day(s)).')
        )
