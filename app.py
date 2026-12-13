from datetime import datetime
import os
import sqlite3
from urllib.parse import urlparse
from flask import Flask, redirect, render_template, request

basedir = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.environ.get("SQLITE_DB_PATH", os.path.join(basedir, "cliques.db"))

app = Flask(
    __name__,
    template_folder=os.path.join(basedir, "templates"),
    static_folder=os.path.join(basedir, "static"),
)

WHATSAPP_LINK_PADRAO = "https://chat.whatsapp.com/BlfLXEyAKUK4Ki9TiDw8JR"
MAX_TEXTO_LEN = 200


def get_whatsapp_link() -> str:
  link = os.environ.get("WHATSAPP_GROUP_LINK", WHATSAPP_LINK_PADRAO).strip()
  parsed = urlparse(link)
  if parsed.scheme == "https" and parsed.netloc:
    return link
  return WHATSAPP_LINK_PADRAO


def validar_imagem_url(url: str) -> str:
  valor = (url or "").strip()[:MAX_TEXTO_LEN]
  if valor.startswith("/static/") and ".." not in valor and "\\" not in valor:
    return valor
  parsed = urlparse(valor)
  if parsed.scheme == "https" and parsed.netloc:
    return valor
  return "/static/logo.jpeg"


def get_db_connection() -> sqlite3.Connection:
  conn = sqlite3.connect(DB_PATH, timeout=10)
  conn.row_factory = sqlite3.Row
  return conn


def init_db() -> None:
  with get_db_connection() as conn:
    cursor = conn.cursor()

    # Tabela existente de cliques
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS cliques (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                data_hora TEXT NOT NULL
            )
            """)

    # Tabela para o carrossel dinâmico de produtos
    cursor.execute("""
            CREATE TABLE IF NOT EXISTS produtos_dinamicos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL UNIQUE,
                preco_antigo TEXT NOT NULL,
                preco_novo TEXT NOT NULL,
                imagem_url TEXT NOT NULL
            )
            """)

    cursor.execute("SELECT COUNT(*) FROM produtos_dinamicos")
    if cursor.fetchone()[0] == 0:
      produtos_iniciais = [
          (
              (
                  "Ar Condicionado Split Inverter 18000 BTUs Hisense Hi-Efficiency"
                  " Frio AS - 220V"
              ),
              "R$ 3.554,44",
              "R$ 2.650,40",
              validar_imagem_url("/static/foto2.jpeg"),
          ),
          (
              "Sofá 3 Lugares Retrátil Lubeck Linho Cinza",
              "R$ 1.089,99",
              "R$ 649,99",
              validar_imagem_url("/static/sofa.jpeg"),
          ),
          (
              "Lava Louças Brastemp 8 Serviços Preta - BLF08AE Preto",
              "R$ 1.943,00",
              "R$ 1.749,00",
              validar_imagem_url("/static/foto3.jpeg"),
          ),
          (
              (
                  "Samsung Smart TV 65 MiniLED 4K M75H + Soundbar Samsung"
                  " HW-B400F Combo"
              ),
              "R$ 4.749,00",
              "R$ 3.464,00",
              validar_imagem_url("/static/foto4.jpeg"),
          ),
          (
              "Tênis Nike Air Monarch Iv Masculino",
              "R$ 699,99",
              "R$ 489,99",
              validar_imagem_url("/static/foto5.jpeg"),
          ),
          (
              "Torneira Banheiro Bica Alta Aço Inox Preto Fosco Quente e Fria",
              "R$ 147,99",
              "R$ 105,44",
              validar_imagem_url("/static/torneira.jpeg"),
          ),
          (
              "Monitor Gamer Tcl 25 Qd-mini Led Full Hd G64 300hz 25g64",
              "R$ 2.300",
              "R$ 989,10",
              validar_imagem_url("/static/tela.jpeg"),
          ),
          (
              "Downy Amaciante de Roupas Concentrado Líquido Brisa Suave 3L",
              "R$ 74,77",
              "R$ 43,10",
              validar_imagem_url("/static/downy.jpeg"),
          ),
          (
              "Kit Edredom Casal + Jogo Lençol 3 Peças Micropercal 400 Fios",
              "R$ 188,36",
              "R$ 161,00",
              validar_imagem_url("/static/edredom.jpeg"),
          ),
      ]
      cursor.executemany(
          """
                INSERT OR IGNORE INTO produtos_dinamicos
                (titulo, preco_antigo, preco_novo, imagem_url)
                VALUES (?, ?, ?, ?)
                """,
          produtos_iniciais,
      )

    conn.commit()


# Garante a criação das tabelas ao iniciar com Gunicorn ou direto
init_db()


@app.after_request
def aplicar_cabecalhos_seguranca(response):
  response.headers.setdefault("X-Content-Type-Options", "nosniff")
  response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
  response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
  return response


def registrar_clique_no_banco() -> int:
  data_hora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
  with get_db_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("INSERT INTO cliques (data_hora) VALUES (?)", (data_hora,))
    conn.commit()
    cursor.execute("SELECT COUNT(*) FROM cliques")
    total = cursor.fetchone()[0]

  print(
      f"\n >>> [SUCESSO] Clique salvo! Total de cliques no banco: {total} em"
      f" {data_hora} <<<\n"
  )
  return total


@app.route("/")
def index():
  with get_db_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("""
            SELECT titulo, preco_antigo, preco_novo, imagem_url
            FROM produtos_dinamicos
            ORDER BY id DESC
            """)
    produtos_db = cursor.fetchall()

  produtos = [
      {
          "titulo": p["titulo"][:MAX_TEXTO_LEN],
          "preco_antigo": p["preco_antigo"][:50],
          "preco_novo": p["preco_novo"][:50],
          "imagem_url": validar_imagem_url(p["imagem_url"]),
      }
      for p in produtos_db
  ]

  return render_template("index.html", produtos=produtos)


# Rota de transição (Obrigado / Redirecionando)
@app.route("/redirecionar")
def redirecionar():
  registrar_clique_no_banco()
  return render_template("obrigado.html", link_whatsapp=get_whatsapp_link())


# Mantida caso queira redirecionamento direto antigo
@app.route("/registrar-clique")
def registrar_clique():
  registrar_clique_no_banco()
  return redirect(get_whatsapp_link())


@app.route("/ver-cliques")
def ver_cliques():
  chave_esperada = os.environ.get("ADMIN_STATS_KEY", "").strip()
  chave_informada = request.args.get("key", "").strip()
  if not chave_esperada or chave_informada != chave_esperada:
    return "Acesso não autorizado.", 403

  with get_db_connection() as conn:
    cursor = conn.cursor()
    cursor.execute("SELECT id, data_hora FROM cliques ORDER BY id DESC")
    registros = [tuple(r) for r in cursor.fetchall()]

  return (
      f"<h1>Total de cliques guardados: {len(registros)}</h1>"
      f"<p>Registros: {registros}</p>"
  )


if __name__ == "__main__":
  debug_mode = os.environ.get("FLASK_DEBUG", "false").strip().lower() == "true"
  port = int(os.environ.get("PORT", "5000"))
  app.run(debug=debug_mode, host="0.0.0.0", port=port)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
