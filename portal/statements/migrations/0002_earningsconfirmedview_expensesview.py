from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("statements", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="EarningsConfirmedView",
            fields=[
                ("id", models.UUIDField(primary_key=True, serialize=False)),
                ("user_id", models.UUIDField()),
                ("platform", models.CharField(max_length=64)),
                ("period_type", models.CharField(max_length=32)),
                ("date_from", models.DateField()),
                ("date_to", models.DateField()),
                ("amount_inr", models.DecimalField(decimal_places=2, max_digits=12)),
                ("trips", models.IntegerField(null=True)),
                (
                    "online_hours",
                    models.DecimalField(decimal_places=2, max_digits=6, null=True),
                ),
                (
                    "incentives_inr",
                    models.DecimalField(decimal_places=2, max_digits=12, null=True),
                ),
            ],
            options={
                "db_table": "v_earnings_confirmed",
                "managed": False,
            },
        ),
        migrations.CreateModel(
            name="ExpensesView",
            fields=[
                ("id", models.UUIDField(primary_key=True, serialize=False)),
                ("user_id", models.UUIDField()),
                ("category", models.CharField(max_length=64)),
                ("amount_inr", models.DecimalField(decimal_places=2, max_digits=12)),
                ("spent_on", models.DateField()),
            ],
            options={
                "db_table": "v_expenses",
                "managed": False,
            },
        ),
    ]
