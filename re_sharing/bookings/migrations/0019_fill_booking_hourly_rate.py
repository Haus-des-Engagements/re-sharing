from decimal import Decimal

from django.db import migrations


def fill_hourly_rate(apps, schema_editor):
    booking_model = apps.get_model("bookings", "Booking")
    bookings = (
        booking_model.objects.filter(
            total_amount__isnull=False, hourly_rate__isnull=True
        )
        .select_related("compensation")
        .order_by("pk")
    )
    changed = []
    for booking in bookings.iterator(chunk_size=1000):
        duration = booking.timespan.upper - booking.timespan.lower
        hours = Decimal(str(duration.total_seconds())) / 3600
        if not hours:
            continue
        rate = booking.compensation.hourly_rate
        if (
            rate is None
            or (hours * rate).quantize(Decimal("0.01")) != booking.total_amount
        ):
            rate = (booking.total_amount / hours).quantize(Decimal("0.0001"))
        booking.hourly_rate = rate
        changed.append(booking)
    booking_model.objects.bulk_update(changed, ["hourly_rate"], batch_size=1000)


class Migration(migrations.Migration):
    """
    Gives existing bookings the hourly rate they were made at: the current rate
    of their compensation where it results in the stored total, otherwise the
    total divided by the hours. No total changes.
    """

    dependencies = [
        ("bookings", "0018_booking_hourly_rate"),
    ]

    operations = [
        migrations.RunPython(fill_hourly_rate, migrations.RunPython.noop),
    ]
