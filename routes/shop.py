from flask import Blueprint, render_template
from db import get_db_connection

shop_bp = Blueprint("shop", __name__)


@shop_bp.route("/tienda")
def shop_home():
    products = []
    amazon_works = []

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT dp.id, dp.work_id, dp.title, dp.slug, dp.description,
                       dp.format_type, dp.price_eur,
                       w.title AS work_title, w.slug AS work_slug
                FROM digital_products dp
                LEFT JOIN works w ON w.id = dp.work_id
                WHERE dp.is_active = 1
                ORDER BY dp.id DESC
                """
            )
            products = cursor.fetchall()

            cursor.execute(
                """
                SELECT id, title, slug, kind, amazon_url, cover_url
                FROM works
                WHERE amazon_url IS NOT NULL AND amazon_url != ''
                ORDER BY sort_order ASC, id DESC
                """
            )
            amazon_works = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "shop.html",
        products=products,
        amazon_works=amazon_works,
    )