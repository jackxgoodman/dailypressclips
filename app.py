import os
import json
from flask import (
    Flask, render_template, request, jsonify,
    redirect, url_for, session, abort
)
import db

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'change-me-in-production-32chars!!')

# ── Config ────────────────────────────────────────────────────────────────────

def _load_admin_password():
    cfg_path = os.path.join(os.path.dirname(__file__), 'config.json')
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path) as f:
                cfg = json.load(f)
            return cfg.get('admin_password', 'admin')
        except Exception:
            pass
    return 'admin'


# ── Init ──────────────────────────────────────────────────────────────────────

with app.app_context():
    db.init_db()


# ── Helpers ───────────────────────────────────────────────────────────────────

def require_admin():
    if not session.get('is_admin'):
        abort(401)


# ── Public routes ─────────────────────────────────────────────────────────────

@app.route('/')
def index():
    buckets = db.get_all_buckets()
    return render_template('index.html', buckets=buckets)


# ── Admin auth ────────────────────────────────────────────────────────────────

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if session.get('is_admin'):
        return redirect(url_for('admin'))
    error = None
    if request.method == 'POST':
        pw = request.form.get('password', '')
        if pw == _load_admin_password():
            session['is_admin'] = True
            return redirect(url_for('admin'))
        error = 'Incorrect password.'
    return render_template('login.html', error=error)


@app.route('/admin/logout')
def admin_logout():
    session.pop('is_admin', None)
    return redirect(url_for('index'))


# ── Admin UI ──────────────────────────────────────────────────────────────────

@app.route('/admin')
def admin():
    if not session.get('is_admin'):
        return redirect(url_for('admin_login'))
    buckets = db.get_all_buckets()
    return render_template('admin.html', buckets=buckets)


# ── Admin API: Buckets ────────────────────────────────────────────────────────

@app.route('/admin/api/buckets', methods=['POST'])
def api_create_bucket():
    require_admin()
    data = request.get_json(force=True)
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'Name is required.'}), 400
    description = (data.get('description') or '').strip()
    keywords = [k.strip() for k in data.get('keywords', []) if k.strip()]
    bucket_id = db.create_bucket(name, description, keywords)
    return jsonify({'id': bucket_id, 'name': name}), 201


@app.route('/admin/api/buckets/<int:bucket_id>', methods=['PUT'])
def api_update_bucket(bucket_id):
    require_admin()
    data = request.get_json(force=True)
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'Name is required.'}), 400
    description = (data.get('description') or '').strip()
    keywords = [k.strip() for k in data.get('keywords', []) if k.strip()]
    db.update_bucket(bucket_id, name, description, keywords)
    return jsonify({'ok': True})


@app.route('/admin/api/buckets/<int:bucket_id>', methods=['DELETE'])
def api_delete_bucket(bucket_id):
    require_admin()
    db.delete_bucket(bucket_id)
    return jsonify({'ok': True})


# ── Admin API: Stories ────────────────────────────────────────────────────────

@app.route('/admin/api/stories', methods=['POST'])
def api_create_story():
    require_admin()
    data = request.get_json(force=True)
    bucket_id = data.get('bucket_id')
    summary = (data.get('summary') or '').strip()
    links = data.get('links', [])
    if not bucket_id or not summary:
        return jsonify({'error': 'bucket_id and summary are required.'}), 400
    valid_links = [
        l for l in links
        if (l.get('url') or '').strip() and (l.get('title') or '').strip()
    ]
    if len(valid_links) < 2:
        return jsonify({'error': 'At least 2 links are required.'}), 400
    if len(valid_links) > 4:
        valid_links = valid_links[:4]
    story_id = db.create_story(bucket_id, summary, valid_links)
    return jsonify({'id': story_id}), 201


@app.route('/admin/api/stories/<int:story_id>', methods=['DELETE'])
def api_delete_story(story_id):
    require_admin()
    db.delete_story(story_id)
    return jsonify({'ok': True})


# ── Error handlers ────────────────────────────────────────────────────────────

@app.errorhandler(401)
def unauthorized(e):
    if request.path.startswith('/admin/api/'):
        return jsonify({'error': 'Unauthorized'}), 401
    return redirect(url_for('admin_login'))


if __name__ == '__main__':
    app.run(debug=True, port=5000)
