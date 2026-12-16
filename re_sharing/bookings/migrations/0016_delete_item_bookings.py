from django.db import migrations

from re_sharing.lending.conversion import check_item_bookings_are_converted
from re_sharing.lending.conversion import check_lendable_resources_are_converted
from re_sharing.lending.conversion import item_bookings


def delete_item_bookings(apps, schema_editor):
    check_item_bookings_are_converted(apps)
    check_lendable_resources_are_converted(apps)

    # their messages go with them
    item_bookings(apps).delete()
    # No booking of a room belongs to a group. If one does it is no loan and
    # stays; deleting the group would delete it.
    apps.get_model("bookings", "Booking").objects.filter(
        booking_group__isnull=False
    ).update(booking_group=None)
    apps.get_model("bookings", "BookingGroup").objects.all().delete()


class Migration(migrations.Migration):
    """
    Deletes the bookings of lendable items and their groups. They are loans in
    the lending app now. Nothing is deleted if an item booking has no loan line
    or a lendable resource has no item.

    Data only; the fields are removed by the next migration, because a table
    cannot be altered in the transaction that deleted from it.
    """

    dependencies = [
        ("bookings", "0015_free_bookings_quota_fields"),
        ("lending", "0004_convert_remaining_lending_data"),
    ]

    operations = [
        migrations.RunPython(delete_item_bookings, migrations.RunPython.noop),
    ]
