from flask import Blueprint, render_template
from db import get_db_connection

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def index():
  featured_works = []
  latest_chapters = []

  conn = get_db_connection()
  try:
    with conn.cursor() as cursor:
      cursor.execute(
        """
        SELECT id, title, slug, kind, synopsis, genre, status,
               cover_url, amazon_url
        FROM works
        WHERE is_featured = 1
        ORDER BY sort_order ASC, id DESC
        LIMIT 6
        """
      )
      featured_works = cursor.fetchall()

      if not featured_works:
        cursor.execute(
            """
            SELECT id, title, slug, kind, synopsis, genre, status,
                   cover_url, amazon_url
            FROM works
            ORDER BY sort_order ASC, id DESC
            LIMIT 6
            """
        )
        featured_works = cursor.fetchall()

        cursor.execute(
            """
            SELECT c.id, c.chapter_number, c.title, c.slug, c.published_at,
                   w.title AS work_title, w.slug AS work_slug, w.kind AS work_kind
            FROM chapters c
            INNER JOIN works w ON w.id = c.work_id
            WHERE c.is_published = 1
            ORDER BY COALESCE(c.published_at, c.created_at) DESC, c.id DESC
            LIMIT 6
            """
        )
        latest_chapters = cursor.fetchall()
  finally:
    conn.close()

    return render_template(
      "index.html",
      featured_works=featured_works,
      latest_chapters=latest_chapters,
    )


@main_bp.route("/sobre-mi")
def about():
  return render_template("about.html")


  