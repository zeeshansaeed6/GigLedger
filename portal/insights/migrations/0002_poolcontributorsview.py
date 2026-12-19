from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("insights", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="PoolContributorsView",
            fields=[
                ("user_id", models.UUIDField(primary_key=True, serialize=False)),
                ("platform", models.CharField(max_length=64)),
                ("area_code", models.CharField(max_length=64, null=True)),
                ("date_from", models.DateField()),
                ("amount_inr", models.DecimalField(decimal_places=2, max_digits=12)),
                (
                    "online_hours",
                    models.DecimalField(decimal_places=2, max_digits=6, null=True),
                ),
            ],
            options={
                "db_table": "v_pool_contributors",
                "managed": False,
            },
        ),
    ]
