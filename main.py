from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import JSONResponse
import requests
from bs4 import BeautifulSoup
import sqlite3

app = FastAPI(title="API Lotofácil Completa", version="1.0")
security = HTTPBasic()

DB_PATH = "lotofacil.db"
URL = "https://asloterias.com.br/resultados/lotofacil"

USUARIO = "admin"
SENHA = "1234"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    return conn

def autenticar(credentials: HTTPBasicCredentials = Depends(security)):
    if credentials.username != USUARIO or credentials.password != SENHA:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha inválidos.",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username

@app.get("/resultados", summary="Retorna todos os concursos da Lotofácil")
def get_resultados():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM resultados ORDER BY concurso DESC")
    dados = cursor.fetchall()
    conn.close()

    resultados = []
    for concurso, data, dezenas in dados:
        resultados.append({
            "concurso": concurso,
            "data": data,
            "dezenas": dezenas.split(",")
        })

    return JSONResponse(content=resultados)

@app.get("/resultado/{numero}", summary="Retorna um concurso específico")
def get_concurso(numero: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM resultados WHERE concurso = ?", (numero,))
    resultado = cursor.fetchone()
    conn.close()

    if not resultado:
        raise HTTPException(status_code=404, detail="Concurso não encontrado")

    concurso, data, dezenas = resultado
    return {
        "concurso": concurso,
        "data": data,
        "dezenas": dezenas.split(",")
    }

@app.post("/atualizar", summary="Atualiza os resultados (protegido)", dependencies=[Depends(autenticar)])
def atualizar_resultados():
    response = requests.get(URL)
    soup = BeautifulSoup(response.text, "html.parser")
    concursos = soup.find_all("div", class_="resultado-loteria")

    conn = get_db_connection()
    cursor = conn.cursor()
    novos = 0

    for concurso in concursos:
        try:
            numero = int(concurso.find("span", class_="numero-concurso").text.strip().replace("Concurso ", ""))
            data = concurso.find("span", class_="data-concurso").text.strip()
            dezenas = [d.text.strip() for d in concurso.find_all("li", class_="dezena")]
            dezenas_str = ",".join(dezenas)

            cursor.execute("SELECT 1 FROM resultados WHERE concurso = ?", (numero,))
            if cursor.fetchone():
                continue

            cursor.execute("INSERT INTO resultados (concurso, data, dezenas) VALUES (?, ?, ?)",
                           (numero, data, dezenas_str))
            novos += 1
        except Exception:
            continue

    conn.commit()
    conn.close()

    return {"mensagem": f"{novos} concursos adicionados."}