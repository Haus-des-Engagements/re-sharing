from django.db import migrations

from re_sharing.lending.conversion import convert_loans


def convert_remaining_lending_data(apps, schema_editor):
    convert_loans(apps)


class Migration(migrations.Migration):
    """
    First step of the cleanup: converts the lendable resources, booking groups
    and item bookings that were added since the first conversion. Time slots,
    closures and the groups that may borrow are not converted again; they may
    have been changed in lending on purpose. Fails, before anything is deleted,
    if an item booking cannot be converted.
    """

    dependencies = [
        ("lending", "0003_lendingpause"),
    ]

    operations = [
        migrations.RunPython(
            convert_remaining_lending_data, migrations.RunPython.noop
        ),
    ]
