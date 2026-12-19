from django.db import migrations, models
from django.utils import timezone


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="PoolStat",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("platform", models.CharField(max_length=64)),
                ("area_code", models.CharField(max_length=64)),
                ("month", models.DateField()),
                ("median_hourly_inr", models.DecimalField(decimal_places=2, max_digits=10)),
                ("contributors", models.PositiveIntegerField()),
                ("computed_at", models.DateTimeField(default=timezone.now)),
            ],
            options={
                "db_table": "pool_stats",
                "ordering": ["-month", "platform", "area_code"],
                "indexes": [
                    models.Index(
                        fields=["area_code", "month"],
                        name="pool_stats_area_month_idx",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=["platform", "area_code", "month"],
                        name="pool_stats_bucket_unique",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(contributors__gte=10),
                        name="pool_stats_min_contributors",
                    ),
                ],
            },
        ),
    ]
