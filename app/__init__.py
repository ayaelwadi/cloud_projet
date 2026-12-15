"""Application de démonstration : gestionnaire de tâches (web + API + PostgreSQL)."""

from flask import Flask, jsonify, render_template, request

from app import db

TITRE_MAX = 200


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024

    @app.after_request
    def entetes_securite(reponse):
        reponse.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        reponse.headers["X-Content-Type-Options"] = "nosniff"
        reponse.headers["X-Frame-Options"] = "DENY"
        reponse.headers["Referrer-Policy"] = "no-referrer"
        return reponse

    @app.get("/")
    def accueil():
        return render_template("index.html")

    @app.get("/health")
    def sante():
        try:
            db.verifier()
        except db.ErreurBase:
            app.logger.exception("Base de données inaccessible")
            return jsonify(status="error"), 503
        return jsonify(status="ok")

    @app.get("/api/tasks")
    def lister():
        return jsonify(db.lister_taches())

    @app.post("/api/tasks")
    def creer():
        donnees = request.get_json(silent=True)
        titre = donnees.get("title") if isinstance(donnees, dict) else None
        if not isinstance(titre, str) or not titre.strip() or "\x00" in titre:
            return jsonify(error="Le champ 'title' est obligatoire."), 400
        titre = titre.strip()
        if len(titre) > TITRE_MAX:
            return jsonify(error=f"Le titre dépasse {TITRE_MAX} caractères."), 400
        return jsonify(db.creer_tache(titre)), 201

    @app.delete("/api/tasks/<uuid:tache_id>")
    def supprimer(tache_id):
        if not db.supprimer_tache(tache_id):
            return jsonify(error="Tâche introuvable."), 404
        return "", 204

    return app
