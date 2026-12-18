from flask import Blueprint, render_template, request, abort
from db import get_db_connection

works_bp = Blueprint("works", __name__)


@works_bp.route("/obras")
def works_list():
    kind = request.args.get("kind", "").strip()
    status = request.args.get("status", "").strip()

    query = """
        SELECT id, title, slug, kind, synopsis, genre, status,
               cover_url, amazon_url
        FROM works
        WHERE 1=1
    """
    params = []

    if kind in ("comic", "story"):
        query += " AND kind = %s"
        params.append(kind)

    if status in ("ongoing", "completed", "pilot"):
        query += " AND status = %s"
        params.append(status)

    query += " ORDER BY sort_order ASC, id DESC"

    works = []
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            works = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "works_list.html",
        works=works,
        selected_kind=kind,
        selected_status=status,
    )


@works_bp.route("/obras/<slug>")
def work_detail(slug):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, title, slug, kind, synopsis, genre, status,
                       cover_url, amazon_url
                FROM works
                WHERE slug = %s
                LIMIT 1
                """,
                (slug,),
            )
            work = cursor.fetchone()

            if not work:
                abort(404)

            cursor.execute(
                """
                SELECT id, chapter_number, title, slug, published_at
                FROM chapters
                WHERE work_id = %s AND is_published = 1
                ORDER BY chapter_number ASC, id ASC
                """,
                (work["id"],),
            )
            chapters = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "work_detail.html",
        work=work,
        chapters=chapters,
    )


    