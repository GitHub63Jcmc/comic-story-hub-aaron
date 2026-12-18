from flask import Blueprint, render_template, abort
from db import get_db_connection

reader_bp = Blueprint("reader", __name__)


@reader_bp.route("/capitulo/<int:chapter_id>")
def read_chapter(chapter_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.id, c.work_id, c.chapter_number, c.title, c.slug,
                c.content_text, c.published_at,
                w.title AS work_title, w.slug AS work_slug, w.kind AS work_kind, w.amazon_url
                FROM chapters c
                INNER JOIN works w ON w.id = c.work_id
                WHERE c.id = %s AND c.is_published = 1
                LIMIT 1
                """,
                (chapter_id,),
            )
            chapter = cursor.fetchone()

            if not chapter:
                abort(404)

            pages = []
            if chapter["work_kind"] == "comic":
                cursor.execute(
                    """
                    SELECT id, page_number, image_url, alt_text
                    FROM chapter_pages
                    WHERE chapter_id = %s
                    ORDER BY page_number ASC, id ASC
                    """,
                    (chapter["id"],),
                )
                pages = cursor.fetchall()

            cursor.execute(
                """
                SELECT id, chapter_number, title
                FROM chapters
                WHERE work_id = %s AND is_published = 1
                  AND (chapter_number < %s OR (chapter_number = %s AND id < %s))
                ORDER BY chapter_number DESC, id DESC
                LIMIT 1
                """,
                (
                    chapter["work_id"],
                    chapter["chapter_number"],
                    chapter["chapter_number"],
                    chapter["id"],
                ),
            )
            prev_chapter = cursor.fetchone()

            cursor.execute(
                """
                SELECT id, chapter_number, title
                FROM chapters
                WHERE work_id = %s AND is_published = 1
                  AND (chapter_number > %s OR (chapter_number = %s AND id > %s))
                ORDER BY chapter_number ASC, id ASC
                LIMIT 1
                """,
                (
                    chapter["work_id"],
                    chapter["chapter_number"],
                    chapter["chapter_number"],
                    chapter["id"],
                ),
            )
            next_chapter = cursor.fetchone()
    finally:
        conn.close()

    return render_template(
        "chapter_reader.html",
        chapter=chapter,
        pages=pages,
        prev_chapter=prev_chapter,
        next_chapter=next_chapter,
    )