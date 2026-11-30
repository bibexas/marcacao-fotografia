import secrets
from datetime import timedelta

from flask import Flask, render_template, session

from marcacao_fotografia import config
from marcacao_fotografia.web.admin import admin_bp
from marcacao_fotografia.web.auth import auth_bp
from marcacao_fotografia.web.fotos import url_foto
from marcacao_fotografia.web.publico import publico_bp
from marcacao_fotografia.web.servicos import fechar_conexao


# Criar e configurar a aplicação Flask
def criar_app() -> Flask:
    app = Flask(__name__)
    if not config.FLASK_SECRET_KEY:
        raise RuntimeError("FLASK_SECRET_KEY não está definida. Confirme o ficheiro .env")
    app.config["SECRET_KEY"] = config.FLASK_SECRET_KEY
    app.config["SESSION_COOKIE_HTTPONLY"] = True      # o JavaScript não lê o cookie
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"     # não vai em pedidos vindos de outros sites
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)
    app.extensions["database_initialized"] = False
    app.teardown_appcontext(fechar_conexao)

    app.register_blueprint(publico_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def disponibilizar_csrf_token():
        token = session.get("_csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return {"csrf_token": token, "url_foto": url_foto}

    # Uma só página de erro, com o texto adequado a cada código
    @app.errorhandler(404)
    def pagina_nao_encontrada(_erro):
        return render_template(
            "erro.html",
            codigo=404,
            titulo="Página não encontrada",
            mensagem="O endereço pode estar incorreto ou a página já não existir.",
        ), 404

    @app.errorhandler(500)
    def erro_interno(_erro):
        return render_template(
            "erro.html",
            codigo=500,
            titulo="Não foi possível concluir o pedido",
            mensagem="Ocorreu um erro inesperado. Tente novamente dentro de alguns minutos.",
        ), 500

    return app


app = criar_app()


if __name__ == "__main__":
    app.run(debug=config.FLASK_DEBUG)
