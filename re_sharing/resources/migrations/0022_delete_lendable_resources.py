from django.db import migrations

from re_sharing.lending.conversion import LENDABLE_ITEM
from re_sharing.lending.conversion import check_lendable_resources_are_converted


def delete_lendable_resources(apps, schema_editor):
    check_lendable_resources_are_converted(apps)

    lendable = apps.get_model("resources", "Resource").objects.filter(
        type=LENDABLE_ITEM
    )
    restrictions = apps.get_model("resources", "ResourceRestriction").objects
    of_items = list(
        restrictions.filter(resources__in=lendable)
        .distinct()
        .values_list("pk", flat=True)
    )

    # with their images, and their links to compensations, restrictions,
    # managers and organization groups; the image files belong to the items now
    lendable.delete()

    # the days are closures in lending; restrictions that also apply to rooms stay
    restrictions.filter(pk__in=of_items, resources__isnull=True).delete()

    # the prices of items: nothing but a daily rate, and nothing uses them
    apps.get_model("resources", "Compensation").objects.filter(
        daily_rate__isnull=False,
        hourly_rate__isnull=True,
        resource__isnull=True,
        booking_of_compensation__isnull=True,
        bookingseries_of_compensation__isnull=True,
        bookingseries_of_fallback_compensation__isnull=True,
    ).delete()


class Migration(migrations.Migration):
    """
    Deletes the lendable resources, which are items in the lending app now,
    the restrictions that applied to them only and the compensations that
    were their prices. Nothing is deleted if a lendable resource has no item.

    Data only; the fields are removed by the next migration.
    """

    dependencies = [
        ("resources", "0021_resource_exempt_from_free_bookings"),
        ("bookings", "0016_delete_item_bookings"),
    ]

    operations = [
        migrations.RunPython(delete_lendable_resources, migrations.RunPython.noop),
    ]
