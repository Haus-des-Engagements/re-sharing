from django.db import migrations

from re_sharing.lending.conversion import convert_lending_data


class Migration(migrations.Migration):
    """
    Copies the lending data from bookings, resources and providers into the
    lending models. The old rows stay until the cleanup, so going back needs
    nothing undone.
    """

    dependencies = [
        ("lending", "0001_initial"),
        ("bookings", "0015_free_bookings_quota_fields"),
        ("resources", "0021_resource_exempt_from_free_bookings"),
        ("providers", "0003_manager_signatory_title"),
        ("organizations", "0027_organizationgroup_can_borrow_equipment"),
    ]

    operations = [
        migrations.RunPython(convert_lending_data, migrations.RunPython.noop),
    ]
