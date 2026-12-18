import os
import re
import uuid
from functools import wraps
from flask import (
    Blueprint,
    current_app,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    abort,
)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename
from config import Config
from datetime import datetime
from db import get_db_connection

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def slugify(text):
    text = (text or "").strip().lower()
    replacements = {
        "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u",
        "ü": "u", "ñ": "n",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-") or "obra"


def admin_required(view_func):
    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Inicia sesión para acceder al panel de administración.", "warning")
            return redirect(url_for("admin.login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped_view


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("is_admin"):
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        valid_user = username == Config.ADMIN_USER
        valid_pass = bool(Config.ADMIN_PASSWORD_HASH) and check_password_hash(
            Config.ADMIN_PASSWORD_HASH, password
        )

        if valid_user and valid_pass:
            session.clear()
            session["is_admin"] = True
            session["admin_user"] = username
            flash("Sesión iniciada correctamente.", "success")
            next_url = request.args.get("next") or url_for("admin.dashboard")
            if not next_url.startswith("/admin"):
                next_url = url_for("admin.dashboard")
            return redirect(next_url)

        flash("Usuario o contraseña incorrectos.", "error")

    return render_template("admin/login.html")


@admin_bp.route("/logout")
def logout():
    session.clear()
    flash("Has cerrado sesión.", "info")
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@admin_required
def dashboard():
    stats = {
        "works_count": 0,
        "chapters_count": 0,
        "products_count": 0,
    }
    recent_works = []

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM works")
            stats["works_count"] = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) AS total FROM chapters")
            stats["chapters_count"] = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) AS total FROM digital_products")
            stats["products_count"] = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT id, title, slug, kind, status, is_featured, sort_order
                FROM works
                ORDER BY sort_order ASC, id DESC
                LIMIT 8
                """
            )
            recent_works = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_works=recent_works,
    )


@admin_bp.route("/obras")
@admin_required
def works_manage():
    works = []
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, title, slug, kind, genre, status,
                       is_featured, sort_order, amazon_url
                FROM works
                ORDER BY sort_order ASC, id DESC
                """
            )
            works = cursor.fetchall()
    finally:
        conn.close()

    return render_template("admin/works_list_admin.html", works=works)


@admin_bp.route("/obras/nueva", methods=["GET", "POST"])
@admin_required
def work_create():
    form_data = {
        "title": "",
        "slug": "",
        "kind": "comic",
        "synopsis": "",
        "genre": "",
        "status": "ongoing",
        "cover_url": "",
        "amazon_url": "",
        "is_featured": True,
        "sort_order": 1,
    }

    if request.method == "POST":
        form_data = {
            "title": request.form.get("title", "").strip(),
            "slug": slugify(request.form.get("slug") or request.form.get("title", "")),
            "kind": request.form.get("kind", "comic").strip(),
            "synopsis": request.form.get("synopsis", "").strip(),
            "genre": request.form.get("genre", "").strip(),
            "status": request.form.get("status", "ongoing").strip(),
            "cover_url": request.form.get("cover_url", "").strip(),
            "amazon_url": request.form.get("amazon_url", "").strip(),
            "is_featured": bool(request.form.get("is_featured")),
            "sort_order": int(request.form.get("sort_order") or 1),
        }

        if form_data["kind"] not in ("comic", "story"):
            form_data["kind"] = "comic"
        if form_data["status"] not in ("ongoing", "completed", "pilot"):
            form_data["status"] = "ongoing"

        if not form_data["title"] or not form_data["synopsis"]:
            flash("El título y la sinopsis son obligatorios.", "error")
        else:
            conn = get_db_connection()
            try:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        INSERT INTO works (
                            title, slug, kind, synopsis, genre, status,
                            cover_url, amazon_url, is_featured, sort_order
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            form_data["title"],
                            form_data["slug"],
                            form_data["kind"],
                            form_data["synopsis"],
                            form_data["genre"] or None,
                            form_data["status"],
                            form_data["cover_url"] or None,
                            form_data["amazon_url"] or None,
                            1 if form_data["is_featured"] else 0,
                            form_data["sort_order"],
                        ),
                    )
                flash("Obra creada correctamente.", "success")
                return redirect(url_for("admin.works_manage"))
            except Exception as exc:
                flash(f"No se pudo guardar la obra: {exc}", "error")
            finally:
                conn.close()

    return render_template(
        "admin/work_form.html",
        work=form_data,
        mode="create",
    )


@admin_bp.route("/obras/<int:work_id>/editar", methods=["GET", "POST"])
@admin_required
def work_edit(work_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT * FROM works WHERE id = %s LIMIT 1", (work_id,))
            work = cursor.fetchone()
            if not work:
                abort(404)

            if request.method == "POST":
                title = request.form.get("title", "").strip()
                slug = slugify(request.form.get("slug") or title)
                kind = request.form.get("kind", "comic").strip()
                synopsis = request.form.get("synopsis", "").strip()
                genre = request.form.get("genre", "").strip()
                status = request.form.get("status", "ongoing").strip()
                cover_url = request.form.get("cover_url", "").strip()
                amazon_url = request.form.get("amazon_url", "").strip()
                is_featured = bool(request.form.get("is_featured"))
                sort_order = int(request.form.get("sort_order") or 1)

                if kind not in ("comic", "story"):
                    kind = "comic"
                if status not in ("ongoing", "completed", "pilot"):
                    status = "ongoing"

                if not title or not synopsis:
                    flash("El título y la sinopsis son obligatorios.", "error")
                else:
                    try:
                        cursor.execute(
                            """
                            UPDATE works
                            SET title = %s,
                                slug = %s,
                                kind = %s,
                                synopsis = %s,
                                genre = %s,
                                status = %s,
                                cover_url = %s,
                                amazon_url = %s,
                                is_featured = %s,
                                sort_order = %s
                            WHERE id = %s
                            """,
                            (
                                title,
                                slug,
                                kind,
                                synopsis,
                                genre or None,
                                status,
                                cover_url or None,
                                amazon_url or None,
                                1 if is_featured else 0,
                                sort_order,
                                work_id,
                            ),
                        )
                        flash("Obra actualizada correctamente.", "success")
                        return redirect(url_for("admin.works_manage"))
                    except Exception as exc:
                        flash(f"No se pudo actualizar la obra: {exc}", "error")

                work.update(
                    {
                        "title": title,
                        "slug": slug,
                        "kind": kind,
                        "synopsis": synopsis,
                        "genre": genre,
                        "status": status,
                        "cover_url": cover_url,
                        "amazon_url": amazon_url,
                        "is_featured": is_featured,
                        "sort_order": sort_order,
                    }
                )
    finally:
        conn.close()

    return render_template(
        "admin/work_form.html",
        work=work,
        mode="edit",
    )


@admin_bp.route("/capitulos")
@admin_required
def chapters_manage():
    work_id = request.args.get("work_id", type=int)
    chapters = []
    works = []

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, title, kind FROM works ORDER BY sort_order ASC, title ASC")
            works = cursor.fetchall()

            sql = """
                SELECT c.id, c.work_id, c.chapter_number, c.title, c.slug,
                       c.is_published, c.published_at,
                       w.title AS work_title, w.kind AS work_kind, w.slug AS work_slug
                FROM chapters c
                JOIN works w ON w.id = c.work_id
            """
            params = []
            if work_id:
                sql += " WHERE c.work_id = %s"
                params.append(work_id)
            sql += " ORDER BY w.sort_order ASC, c.chapter_number ASC, c.id DESC"

            cursor.execute(sql, params)
            chapters = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "admin/chapters_list_admin.html",
        chapters=chapters,
        works=works,
        selected_work_id=work_id,
    )


@admin_bp.route("/capitulos/nuevo", methods=["GET", "POST"])
@admin_required
def chapter_create():
    preselected_work_id = request.args.get("work_id", type=int)
    form_data = {
        "work_id": preselected_work_id,
        "chapter_number": 1,
        "title": "",
        "slug": "",
        "content_text": "",
        "is_published": True,
    }

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, title, kind FROM works ORDER BY sort_order ASC, title ASC")
            works = cursor.fetchall()

            if not form_data["work_id"] and works:
                form_data["work_id"] = works[0]["id"]

            if request.method == "POST":
                try:
                    chapter_number = float(request.form.get("chapter_number") or 1)
                except ValueError:
                    chapter_number = 1.0

                form_data = {
                    "work_id": request.form.get("work_id", type=int),
                    "chapter_number": chapter_number,
                    "title": request.form.get("title", "").strip(),
                    "slug": slugify(request.form.get("slug") or request.form.get("title", "")),
                    "content_text": request.form.get("content_text", ""),
                    "is_published": bool(request.form.get("is_published")),
                }

                if not form_data["work_id"] or not form_data["title"]:
                    flash("Selecciona una obra e indica el título del capítulo.", "error")
                else:
                    try:
                        cursor.execute(
                            """
                            INSERT INTO chapters (
                                work_id, chapter_number, title, slug,
                                content_text, is_published, published_at
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                form_data["work_id"],
                                form_data["chapter_number"],
                                form_data["title"],
                                form_data["slug"],
                                form_data["content_text"] or None,
                                1 if form_data["is_published"] else 0,
                                datetime.now() if form_data["is_published"] else None,
                            ),
                        )
                        conn.commit()
                        flash("Capítulo creado correctamente.", "success")
                        return redirect(url_for("admin.chapters_manage", work_id=form_data["work_id"]))
                    except Exception as exc:
                        flash(f"No se pudo guardar el capítulo: {exc}", "error")
    finally:
        conn.close()

    return render_template(
        "admin/chapters_form.html",
        chapter=form_data,
        works=works,
        mode="create",
    )


@admin_bp.route("/capitulos/<int:chapter_id>/editar", methods=["GET", "POST"])
@admin_required
def chapter_edit(chapter_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, title, kind FROM works ORDER BY sort_order ASC, title ASC")
            works = cursor.fetchall()

            cursor.execute("SELECT * FROM chapters WHERE id = %s LIMIT 1", (chapter_id,))
            chapter = cursor.fetchone()
            if not chapter:
                abort(404)

            if request.method == "POST":
                try:
                    chapter_number = float(request.form.get("chapter_number") or 1)
                except ValueError:
                    chapter_number = 1.0

                work_id = request.form.get("work_id", type=int) or chapter["work_id"]
                title = request.form.get("title", "").strip()
                slug = slugify(request.form.get("slug") or title)
                content_text = request.form.get("content_text", "")
                is_published = bool(request.form.get("is_published"))
                if is_published:
                    published_at = chapter.get("published_at") or datetime.now()
                else:
                    published_at = None

                if not title:
                    flash("El título del capítulo es obligatorio.", "error")
                else:
                    try:
                        cursor.execute(
                            """
                            UPDATE chapters
                            SET work_id = %s,
                                chapter_number = %s,
                                title = %s,
                                slug = %s,
                                content_text = %s,
                                is_published = %s,
                                published_at = %s
                            WHERE id = %s
                            """,
                            (
                                work_id,
                                chapter_number,
                                title,
                                slug,
                                content_text or None,
                                1 if is_published else 0,
                                published_at,
                                chapter_id,
                            ),
                        )
                        conn.commit()
                        flash("Capítulo actualizado correctamente.", "success")
                        return redirect(url_for("admin.chapters_manage", work_id=work_id))
                    except Exception as exc:
                        flash(f"No se pudo actualizar el capítulo: {exc}", "error")

                chapter.update(
                    {
                        "work_id": work_id,
                        "chapter_number": chapter_number,
                        "title": title,
                        "slug": slug,
                        "content_text": content_text,
                        "is_published": is_published,
                        "published_at": published_at,
                    }
                )
    finally:
        conn.close()

    return render_template(
        "admin/chapters_form.html",
        chapter=chapter,
        works=works,
        mode="edit",
    )


ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "svg"}


def _save_uploaded_page_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None

    original_name = secure_filename(file_storage.filename)
    if "." not in original_name:
        raise ValueError("El archivo de imagen no tiene extensión válida.")

    ext = original_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError(
            f"Formato no permitido (.{ext}). Usa: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}."
        )

    upload_dir = current_app.config.get("UPLOAD_FOLDER") or os.path.join(
        current_app.root_path, "static", "uploads"
    )
    os.makedirs(upload_dir, exist_ok=True)

    unique_name = f"page-{uuid.uuid4().hex[:10]}.{ext}"
    file_path = os.path.join(upload_dir, unique_name)
    file_storage.save(file_path)
    return f"/static/uploads/{unique_name}"


def _resolve_page_image(file_storage, image_url_input, fallback_url=None):
    clean_url = (image_url_input or "").strip()
    if file_storage and file_storage.filename:
        return _save_uploaded_page_image(file_storage)
    if clean_url:
        return clean_url
    return fallback_url


@admin_bp.route("/paginas")
@admin_required
def pages_manage():
    chapter_id = request.args.get("chapter_id", type=int)
    pages = []
    chapters = []

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.id, c.chapter_number, c.title, w.title AS work_title, w.kind AS work_kind
                FROM chapters c
                JOIN works w ON w.id = c.work_id
                ORDER BY w.sort_order ASC, w.title ASC, c.chapter_number ASC, c.id DESC
                """
            )
            chapters = cursor.fetchall()

            sql = """
                SELECT p.id, p.chapter_id, p.page_number, p.image_url, p.alt_text,
                       c.chapter_number, c.title AS chapter_title,
                       w.id AS work_id, w.title AS work_title, w.kind AS work_kind
                FROM chapter_pages p
                JOIN chapters c ON c.id = p.chapter_id
                JOIN works w ON w.id = c.work_id
            """
            params = []
            if chapter_id:
                sql += " WHERE p.chapter_id = %s"
                params.append(chapter_id)
            sql += " ORDER BY w.sort_order ASC, c.chapter_number ASC, p.page_number ASC, p.id ASC"

            cursor.execute(sql, params)
            pages = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "admin/pages_list_admin.html",
        pages=pages,
        chapters=chapters,
        selected_chapter_id=chapter_id,
    )


@admin_bp.route("/paginas/nueva", methods=["GET", "POST"])
@admin_required
def page_create():
    preselected_chapter_id = request.args.get("chapter_id", type=int)
    form_data = {
        "chapter_id": preselected_chapter_id,
        "page_number": 1,
        "image_url": "",
        "alt_text": "",
    }

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.id, c.chapter_number, c.title, w.title AS work_title, w.kind AS work_kind
                FROM chapters c
                JOIN works w ON w.id = c.work_id
                ORDER BY w.sort_order ASC, w.title ASC, c.chapter_number ASC, c.id DESC
                """
            )
            chapters = cursor.fetchall()

            if not form_data["chapter_id"] and chapters:
                form_data["chapter_id"] = chapters[0]["id"]

            if request.method == "POST":
                try:
                    page_number = int(request.form.get("page_number") or 1)
                except ValueError:
                    page_number = 1

                form_data = {
                    "chapter_id": request.form.get("chapter_id", type=int),
                    "page_number": max(1, page_number),
                    "image_url": request.form.get("image_url", "").strip(),
                    "alt_text": request.form.get("alt_text", "").strip(),
                }

                if not form_data["chapter_id"]:
                    flash("Selecciona un capítulo.", "error")
                else:
                    try:
                        resolved_image = _resolve_page_image(
                            request.files.get("image_file"),
                            form_data["image_url"],
                            fallback_url=None,
                        )
                        if not resolved_image:
                            raise ValueError("Sube una imagen o indica una URL de imagen.")

                        cursor.execute(
                            """
                            INSERT INTO chapter_pages (
                                chapter_id, page_number, image_url, alt_text
                            ) VALUES (%s, %s, %s, %s)
                            """,
                            (
                                form_data["chapter_id"],
                                form_data["page_number"],
                                resolved_image,
                                form_data["alt_text"] or None,
                            ),
                        )
                        conn.commit()
                        flash("Página añadida correctamente.", "success")
                        return redirect(
                            url_for("admin.pages_manage", chapter_id=form_data["chapter_id"])
                        )
                    except Exception as exc:
                        flash(f"No se pudo guardar la página: {exc}", "error")
    finally:
        conn.close()

    return render_template(
        "admin/page_form.html",
        page=form_data,
        chapters=chapters,
        mode="create",
    )


@admin_bp.route("/paginas/<int:page_id>/editar", methods=["GET", "POST"])
@admin_required
def page_edit(page_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.id, c.chapter_number, c.title, w.title AS work_title, w.kind AS work_kind
                FROM chapters c
                JOIN works w ON w.id = c.work_id
                ORDER BY w.sort_order ASC, w.title ASC, c.chapter_number ASC, c.id DESC
                """
            )
            chapters = cursor.fetchall()

            cursor.execute("SELECT * FROM chapter_pages WHERE id = %s LIMIT 1", (page_id,))
            page = cursor.fetchone()
            if not page:
                abort(404)

            if request.method == "POST":
                try:
                    page_number = int(request.form.get("page_number") or 1)
                except ValueError:
                    page_number = 1

                chapter_id = request.form.get("chapter_id", type=int) or page["chapter_id"]
                page_number = max(1, page_number)
                image_url_input = request.form.get("image_url", "").strip()
                alt_text = request.form.get("alt_text", "").strip()

                try:
                    resolved_image = _resolve_page_image(
                        request.files.get("image_file"),
                        image_url_input,
                        fallback_url=page["image_url"],
                    )
                    if not resolved_image:
                        raise ValueError("La página necesita una imagen o URL válida.")

                    cursor.execute(
                        """
                        UPDATE chapter_pages
                        SET chapter_id = %s,
                            page_number = %s,
                            image_url = %s,
                            alt_text = %s
                        WHERE id = %s
                        """,
                        (
                            chapter_id,
                            page_number,
                            resolved_image,
                            alt_text or None,
                            page_id,
                        ),
                    )
                    conn.commit()
                    flash("Página actualizada correctamente.", "success")
                    return redirect(url_for("admin.pages_manage", chapter_id=chapter_id))
                except Exception as exc:
                    flash(f"No se pudo actualizar la página: {exc}", "error")

                page.update(
                    {
                        "chapter_id": chapter_id,
                        "page_number": page_number,
                        "image_url": image_url_input or page["image_url"],
                        "alt_text": alt_text,
                    }
                )
    finally:
        conn.close()

    return render_template(
        "admin/page_form.html",
        page=page,
        chapters=chapters,
        mode="edit",
    )


@admin_bp.route("/paginas/<int:page_id>/eliminar", methods=["POST"])
@admin_required
def page_delete(page_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, chapter_id, image_url FROM chapter_pages WHERE id = %s LIMIT 1",
                (page_id,),
            )
            page = cursor.fetchone()
            if not page:
                abort(404)

            chapter_id = page["chapter_id"]
            cursor.execute("DELETE FROM chapter_pages WHERE id = %s", (page_id,))
            conn.commit()

            # Borra el archivo local solo si está dentro de /static/uploads/
            img_url = page.get("image_url") or ""
            if img_url.startswith("/static/uploads/"):
                rel_name = img_url.removeprefix("/static/uploads/")
                upload_dir = current_app.config.get("UPLOAD_FOLDER") or os.path.join(
                    current_app.root_path, "static", "uploads"
                )
                disk_path = os.path.abspath(os.path.join(upload_dir, rel_name))
                if disk_path.startswith(os.path.abspath(upload_dir)) and os.path.isfile(disk_path):
                    os.remove(disk_path)

            flash("Página eliminada.", "info")
            return redirect(url_for("admin.pages_manage", chapter_id=chapter_id))
    finally:
        conn.close()


ALLOWED_PRODUCT_EXTENSIONS = {"pdf", "zip", "epub", "cbz", "cbr", "mobi"}

def _get_products_upload_dir():
    base_upload = current_app.config.get("UPLOAD_FOLDER") or os.path.join(
        current_app.root_path, "static", "uploads"
    )
    return os.path.join(base_upload, "products")

def _save_uploaded_product_file(file_storage):
    if not file_storage or not file_storage.filename:
        return None

    original_name = secure_filename(file_storage.filename)
    if "." not in original_name:
        raise ValueError("El archivo del producto no tiene extensión válida.")

    ext = original_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_PRODUCT_EXTENSIONS:
        raise ValueError(
            f"Formato de archivo no permitido (.{ext}). Usa: {', '.join(sorted(ALLOWED_PRODUCT_EXTENSIONS))}."
        )

    upload_dir = _get_products_upload_dir()
    os.makedirs(upload_dir, exist_ok=True)

    unique_name = f"product-{uuid.uuid4().hex[:10]}.{ext}"
    file_path = os.path.join(upload_dir, unique_name)
    file_storage.save(file_path)
    return f"/static/uploads/products/{unique_name}"

def _resolve_product_file(file_storage, file_path_input, fallback_path=None):
    clean_path = (file_path_input or "").strip()
    if file_storage and file_storage.filename:
        return _save_uploaded_product_file(file_storage)
    if clean_path:
        return clean_path
    return fallback_path

def _delete_local_product_file(stored_path):
    clean_path = (stored_path or "").strip()
    if not clean_path.startswith("/static/uploads/products/"):
        return
    rel_name = clean_path.removeprefix("/static/uploads/products/")
    upload_dir = os.path.abspath(_get_products_upload_dir())
    disk_path = os.path.abspath(os.path.join(upload_dir, rel_name))
    if disk_path.startswith(upload_dir) and os.path.isfile(disk_path):
        os.remove(disk_path)


@admin_bp.route("/productos")
@admin_required
def products_manage():
    work_id = request.args.get("work_id", type=int)
    products = []
    works = []

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, title FROM works ORDER BY sort_order ASC, title ASC")
            works = cursor.fetchall()

            sql = """
                SELECT p.id, p.work_id, p.title, p.slug, p.description,
                       p.format_type, p.price_eur, p.file_path, p.is_active, p.created_at,
                       w.title AS work_title
                FROM digital_products p
                LEFT JOIN works w ON w.id = p.work_id
            """
            params = []
            if work_id:
                sql += " WHERE p.work_id = %s"
                params.append(work_id)
            sql += " ORDER BY p.id DESC"

            cursor.execute(sql, params)
            products = cursor.fetchall()
    finally:
        conn.close()

    return render_template(
        "admin/products_list_admin.html",
        products=products,
        works=works,
        selected_work_id=work_id,
    )


@admin_bp.route("/productos/nuevo", methods=["GET", "POST"])
@admin_required
def product_create():
    preselected_work_id = request.args.get("work_id", type=int)
    form_data = {
        "work_id": preselected_work_id,
        "title": "",
        "slug": "",
        "description": "",
        "format_type": "pdf",
        "price_eur": "0.00",
        "file_path": "",
        "is_active": True,
    }

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, title FROM works ORDER BY sort_order ASC, title ASC")
            works = cursor.fetchall()

            if request.method == "POST":
                raw_price = (request.form.get("price_eur") or "0").replace(",", ".").strip()
                try:
                    price_eur = max(0.0, float(raw_price))
                except ValueError:
                    price_eur = 0.0

                form_data = {
                    "work_id": request.form.get("work_id", type=int),
                    "title": request.form.get("title", "").strip(),
                    "slug": slugify(request.form.get("slug") or request.form.get("title", "")),
                    "description": request.form.get("description", "").strip(),
                    "format_type": (request.form.get("format_type") or "pdf").strip().lower(),
                    "price_eur": f"{price_eur:.2f}",
                    "file_path": request.form.get("file_path", "").strip(),
                    "is_active": bool(request.form.get("is_active")),
                }

                if not form_data["title"]:
                    flash("El título del producto es obligatorio.", "error")
                else:
                    try:
                        resolved_file = _resolve_product_file(
                            request.files.get("product_file"),
                            form_data["file_path"],
                            fallback_path=None,
                        )
                        if not form_data["format_type"] and resolved_file and "." in resolved_file:
                            form_data["format_type"] = resolved_file.rsplit(".", 1)[1].lower()

                        cursor.execute(
                            """
                            INSERT INTO digital_products (
                                work_id, title, slug, description, format_type,
                                price_eur, file_path, is_active
                            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                form_data["work_id"] or None,
                                form_data["title"],
                                form_data["slug"],
                                form_data["description"] or None,
                                form_data["format_type"] or "pdf",
                                price_eur,
                                resolved_file or None,
                                1 if form_data["is_active"] else 0,
                            ),
                        )
                        conn.commit()
                        flash("Producto digital creado correctamente.", "success")
                        return redirect(url_for("admin.products_manage"))
                    except Exception as exc:
                        flash(f"No se pudo guardar el producto: {exc}", "error")
    finally:
        conn.close()

    return render_template(
        "admin/products_form.html",
        product=form_data,
        works=works,
        mode="create",
    )


@admin_bp.route("/productos/<int:product_id>/editar", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, title FROM works ORDER BY sort_order ASC, title ASC")
            works = cursor.fetchall()

            cursor.execute("SELECT * FROM digital_products WHERE id = %s LIMIT 1", (product_id,))
            product = cursor.fetchone()
            if not product:
                abort(404)

            if request.method == "POST":
                raw_price = (request.form.get("price_eur") or "0").replace(",", ".").strip()
                try:
                    price_eur = max(0.0, float(raw_price))
                except ValueError:
                    price_eur = float(product.get("price_eur") or 0.0)

                work_id = request.form.get("work_id", type=int)
                title = request.form.get("title", "").strip()
                slug = slugify(request.form.get("slug") or title)
                description = request.form.get("description", "").strip()
                format_type = (request.form.get("format_type") or "pdf").strip().lower()
                file_path_input = request.form.get("file_path", "").strip()
                is_active = bool(request.form.get("is_active"))
                old_file = product.get("file_path")

                if not title:
                    flash("El título del producto es obligatorio.", "error")
                else:
                    try:
                        uploaded_file = request.files.get("product_file")
                        resolved_file = _resolve_product_file(
                            uploaded_file,
                            file_path_input,
                            fallback_path=old_file,
                        )

                        cursor.execute(
                            """
                            UPDATE digital_products
                            SET work_id = %s,
                                title = %s,
                                slug = %s,
                                description = %s,
                                format_type = %s,
                                price_eur = %s,
                                file_path = %s,
                                is_active = %s
                            WHERE id = %s
                            """,
                            (
                                work_id or None,
                                title,
                                slug,
                                description or None,
                                format_type or "pdf",
                                price_eur,
                                resolved_file or None,
                                1 if is_active else 0,
                                product_id,
                            ),
                        )
                        conn.commit()

                        if resolved_file != old_file:
                            _delete_local_product_file(old_file)

                        flash("Producto digital actualizado correctamente.", "success")
                        return redirect(url_for("admin.products_manage"))
                    except Exception as exc:
                        flash(f"No se pudo actualizar el producto: {exc}", "error")

                product.update(
                    {
                        "work_id": work_id,
                        "title": title,
                        "slug": slug,
                        "description": description,
                        "format_type": format_type,
                        "price_eur": f"{price_eur:.2f}",
                        "file_path": file_path_input or old_file,
                        "is_active": is_active,
                    }
                )
    finally:
        conn.close()

    return render_template(
        "admin/products_form.html",
        product=product,
        works=works,
        mode="edit",
    )


@admin_bp.route("/productos/<int:product_id>/eliminar", methods=["POST"])
@admin_required
def product_delete(product_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, file_path FROM digital_products WHERE id = %s LIMIT 1",
                (product_id,),
            )
            product = cursor.fetchone()
            if not product:
                abort(404)

            cursor.execute("DELETE FROM digital_products WHERE id = %s", (product_id,))
            conn.commit()
            _delete_local_product_file(product.get("file_path"))

            flash("Producto digital eliminado.", "info")
            return redirect(url_for("admin.products_manage"))
    finally:
        conn.close()






