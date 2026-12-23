from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("fab", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="interest_steps",
            field=models.ManyToManyField(blank=True, to="fab.processstep"),
        ),
        migrations.AddField(
            model_name="user",
            name="followings",
            field=models.ManyToManyField(
                blank=True, related_name="followers", to="accounts.user"
            ),
        ),
    ]
