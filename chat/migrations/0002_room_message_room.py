"""
chat/migrations/0002_room_message_room.py

Adds the Room model and a room FK to Message.
Migrates existing messages into a 'general' room.
"""

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('chat', '0001_initial'),
    ]

    operations = [
        # 1. Create Room table
        migrations.CreateModel(
            name='Room',
            fields=[
                ('id',         models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name',       models.CharField(max_length=40)),
                ('slug',       models.SlugField(max_length=40, unique=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={'ordering': ['name']},
        ),

        # 2. Seed the 'general' room so existing messages have a target
        migrations.RunSQL(
            sql="INSERT INTO chat_room (name, slug, created_at) VALUES ('general', 'general', datetime('now'))",
            reverse_sql="DELETE FROM chat_room WHERE slug = 'general'",
        ),

        # 3. Add nullable room FK to Message
        migrations.AddField(
            model_name='message',
            name='room',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='messages',
                to='chat.room',
            ),
        ),

        # 4. Point all existing messages at the 'general' room
        migrations.RunSQL(
            sql="UPDATE chat_message SET room_id = (SELECT id FROM chat_room WHERE slug = 'general')",
            reverse_sql="UPDATE chat_message SET room_id = NULL",
        ),

        # 5. Make room non-nullable now that all rows are populated
        migrations.AlterField(
            model_name='message',
            name='room',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='messages',
                to='chat.room',
            ),
        ),

        # 6. Add composite index on (room_id, created_at)
        migrations.AddIndex(
            model_name='message',
            index=models.Index(fields=['room', 'created_at'], name='chat_msg_room_ts_idx'),
        ),

        # 7. Drop the old single-column created_at index (now superseded)
        migrations.AlterField(
            model_name='message',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True),
        ),
    ]
