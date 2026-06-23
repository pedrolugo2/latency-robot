#Imports para execução da DLL
from datetime import *
from profitTypes import *
from datetime import *
import sqlite3
from sqlite3 import Error
import logging
import time


def NResultToString(nResult: int) -> str:
    if nResult == NL_INTERNAL_ERROR:
        return "NL_INTERNAL_ERROR"
    elif nResult == NL_NOT_INITIALIZED:
        return "NL_NOT_INITIALIZED"
    elif nResult == NL_INVALID_ARGS:
        return "NL_INVALID_ARGS"
    elif nResult == NL_WAITING_SERVER:
        return "NL_WAITING_SERVER"
    elif nResult == NL_NO_LOGIN:
        return "NL_NO_LOGIN"
    elif nResult == NL_NO_LICENSE:
        return "NL_NO_LICENSE"
    elif nResult == NL_PASSWORD_HASH_SHA1:
        return "NL_PASSWORD_HASH_SHA1"
    elif nResult == NL_PASSWORD_HASH_MD5:
        return "NL_PASSWORD_HASH_MD5"
    elif nResult == NL_OUT_OF_RANGE:
        return "NL_OUT_OF_RANGE"
    elif nResult == NL_MARKET_ONLY:
        return "NL_MARKET_ONLY"
    elif nResult == NL_NO_POSITION:
        return "NL_NO_POSITION"
    elif nResult == NL_NOT_FOUND:
        return "NL_NOT_FOUND"
    elif nResult == NL_VERSION_NOT_SUPPORTED:
        return "NL_VERSION_NOT_SUPPORTED"
    elif nResult == NL_OCO_NO_RULES:
        return "NL_OCO_NO_RULES"
    elif nResult == NL_EXCHANGE_UNKNOWN:
        return "NL_EXCHANGE_UNKNOWN"
    elif nResult == NL_NO_OCO_DEFINED:
        return "NL_NO_OCO_DEFINED"
    elif nResult == NL_INVALID_SERIE:
        return "NL_INVALID_SERIE"
    elif nResult == NL_LICENSE_NOT_ALLOWED:
        return "NL_LICENSE_NOT_ALLOWED"
    elif nResult == NL_NOT_HARD_LOGOUT:
        return "NL_NOT_HARD_LOGOUT"
    elif nResult == NL_SERIE_NO_HISTORY:
        return "NL_SERIE_NO_HISTORY"
    elif nResult == NL_ASSET_NO_DATA:
        return "NL_ASSET_NO_DATA"
    elif nResult == NL_SERIE_NO_DATA:
        return "NL_SERIE_NO_DATA"
    elif nResult == NL_HAS_STRATEGY_RUNNING:
        return "NL_HAS_STRATEGY_RUNNING"
    elif nResult == NL_SERIE_NO_MORE_HISTORY:
        return "NL_SERIE_NO_MORE_HISTORY"
    elif nResult == NL_SERIE_MAX_COUNT:
        return "NL_SERIE_MAX_COUNT"
    elif nResult == NL_DUPLICATE_RESOURCE:
        return "NL_DUPLICATE_RESOURCE"
    elif nResult == NL_UNSIGNED_CONTRACT:
        return "NL_UNSIGNED_CONTRACT"
    elif nResult == NL_NO_PASSWORD:
        return "NL_NO_PASSWORD"
    elif nResult == NL_NO_USER:
        return "NL_NO_USER"
    elif nResult == NL_FILE_ALREADY_EXISTS:
        return "NL_FILE_ALREADY_EXISTS"
    elif nResult == NL_INVALID_TICKER:
        return "NL_INVALID_TICKER"
    elif nResult == NL_NOT_MASTER_ACCOUNT:
        return "NL_NOT_MASTER_ACCOUNT"
    else:
        return str(nResult)
    
def IsErrorCode(value):
    return value >= NL_LAST_ERROR_CODE and value <= NL_FIRST_ERROR_CODE

def datetime_to_systemtime(dt):
     return SystemTime(
        wYear=dt.year,
        wMonth=dt.month,
        wDayOfWeek=dt.weekday(),
        wDay=dt.day,
        wHour=dt.hour,
        wMinute=dt.minute,
        wSecond=dt.second,
        wMilliseconds=int(dt.microsecond / 1000)
     )

def systemtime_to_datetime(st):
    return datetime(
        year=st.wYear,
        month=st.wMonth,
        day=st.wDay,
        hour=st.wHour,
        minute=st.wMinute,
        second=st.wSecond,
        microsecond=st.wMilliseconds * 1000
    )

def evalDllReturn(function: str, ret: int) -> bool:
    if ret < NL_OK:
        print("{0}: {1}".format(
            function,
            NResultToString(ret)
        ))

        return False
    else:
        return True

def orderStatusToString(orderStatus: int) -> str:
    if orderStatus== 0:
        return "New"
    elif orderStatus == 1:
        return "PartiallyFilled"
    elif orderStatus == 2:
        return "Filled"
    elif orderStatus == 3:
        return "DoneForDay"
    elif orderStatus == 4:
        return "Canceled"
    elif orderStatus == 5:
        return "Replaced"
    elif orderStatus == 6:
        return "PendingCancel"
    elif orderStatus == 7:
        return "Stopped"
    elif orderStatus == 8:
        return "Rejected"
    elif orderStatus == 9:
        return "Suspended"
    elif orderStatus == 10:
         return "PendingNew"
    elif orderStatus == 11:
         return "Calculated"
    elif orderStatus == 12:
         return "Expired"
    elif orderStatus == 13:
         return "AcceptedForBidding"
    elif orderStatus == 14:
         return "PendingReplace"
    elif orderStatus == 15:
         return "PartiallyFilledCanceled"
    elif orderStatus == 16:
         return "Received"
    elif orderStatus == 17:
         return "PartiallyFilledExpired"
    elif orderStatus == 18:
         return "PartiallyFilledRejected"
    elif orderStatus == 200:
         return "Unknown"
    elif orderStatus == 201:
         return "HadesCreated"
    elif orderStatus == 202:
         return "BrokerSent"
    elif orderStatus == 203:
         return "ClientCreated"
    elif orderStatus == 204:
         return "OrderNotCreated"
    elif orderStatus == 205:
         return "CanceledByAdmin"
    elif orderStatus == 206:
         return "DelayFixGateway"
    elif orderStatus == 207:
         return "ScheduledOrder"
    else:
        return str(orderStatus)

def create_connection(db_file="latency_database.db"):
    """
    Cria e retorna uma conexão com um banco de dados SQLite.
    :param db_file: O nome do arquivo do banco de dados.
    :return: Objeto de conexão ou None se ocorrer um erro.
    """
    conn = None
    try:
        conn = sqlite3.connect(db_file)
        logging.info(f"Conexão com SQLite DB estabelecida: {db_file}")
        return conn
    except Error as e:
        logging.error(f"Erro ao conectar ao SQLite: {e}")
        return None

def create_latency_table(conn):
    """
    Cria a tabela para logar as latências, se ela não existir.
    :param conn: Objeto de conexão com o banco de dados.
    """
    create_table_sql = """
    CREATE TABLE IF NOT EXISTS latency_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        AccountID TEXT,
        ClOrderID TEXT,
        OrderStatus TEXT,
        TextMessage TEXT,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        ticker TEXT NOT NULL,
        order_type INTEGER NOT NULL,
        price REAL NOT NULL,
        quantity INTEGER NOT NULL,
        latency_ms REAL NOT NULL
    );
    """
    try:
        cursor = conn.cursor()
        cursor.execute(create_table_sql)
        conn.commit()
        logging.info("Tabela 'latency_log' verificada/criada com sucesso.")
    except Error as e:
        logging.error(f"Erro ao criar a tabela no SQLite: {e}")

def log_latency(conn, AccountID, ClOrderID, OrderStatus, TextMessage, ticker, order_type, price, quantity, latency_ms=0):
    """
    Insere um novo registro de medição de latência na tabela.
    :param conn: Objeto de conexão com o banco de dados.
    :param ticker: O ativo da operação (ex: 'WINV25').
    :param order_type: O tipo de ordem (ex: 'COMPRA LIMITADA').
    :param price: O preço da ordem.
    :param quantity: A quantidade de contratos/ações.
    :param latency_ms: A latência apurada em milissegundos.
    :return: O ID do registro inserido.
    """
    sql = ''' INSERT INTO latency_log(AccountID, ClOrderID, OrderStatus, TextMessage, ticker, order_type, price, quantity, latency_ms, timestamp)
              VALUES(?,?,?,?,?,?,?,?,?,?) '''
    try:
        cursor = conn.cursor()
        cursor.execute(sql, (AccountID, ClOrderID, OrderStatus, TextMessage, ticker, order_type, price, quantity, latency_ms, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        conn.commit()
        logging.info(f"Latência de {latency_ms:.2f}ms para {ticker} registrada no banco de dados.")
        return cursor.lastrowid
    except Error as e:
        logging.error(f"Erro ao inserir log de latência no SQLite: {e}")
        return None


def _ensure_sync_state_table(conn):
    """Cria a tabela de controle de sincronização com Firestore, se não existir."""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS firestore_sync_state (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                last_synced_id INTEGER NOT NULL DEFAULT 0
            )
        """)
        cursor.execute("INSERT OR IGNORE INTO firestore_sync_state(id, last_synced_id) VALUES(1, 0)")
        conn.commit()
    except Error as e:
        logging.error(f"Erro ao criar tabela firestore_sync_state: {e}")


def sync_pending_to_firestore(sqlite_conn, fs_client, collection="latency_log", limit=500):
    """
    Lê os registros ainda não sincronizados do SQLite e os envia ao Firestore em batch.
    Projetada para ser chamada nos intervalos de espera entre ordens — não depende de
    dados em memória: o ponteiro de progresso fica na tabela 'firestore_sync_state'.

    :param sqlite_conn: Conexão SQLite já aberta (mesma usada pelo robô).
    :param fs_client:   Cliente Firestore (firebase_admin.firestore.client()).
    :param collection:  Nome da coleção no Firestore (padrão: 'latency_log').
    :param limit:       Máximo de documentos enviados por chamada.
    :return:            Número de registros sincronizados nesta chamada.
    """
    from datetime import timezone, timedelta
    BRT = timezone(timedelta(hours=-3))

    if sqlite_conn is None:
        logging.warning("sync_pending_to_firestore: conexão SQLite é None, pulando sync.")
        return 0

    _ensure_sync_state_table(sqlite_conn)

    try:
        cursor = sqlite_conn.cursor()

        # 1. Recupera o último id sincronizado (persistido no SQLite)
        cursor.execute("SELECT last_synced_id FROM firestore_sync_state WHERE id = 1")
        row = cursor.fetchone()
        last_id = row[0] if row else 0

        # 2. Busca apenas os registros novos e com latência válida
        cursor.execute(
            "SELECT * FROM latency_log WHERE id > ? AND latency_ms > 0 ORDER BY id LIMIT ?",
            (last_id, limit)
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, r)) for r in cursor.fetchall()]

        if not rows:
            return 0

        # 3. Monta o batch e envia ao Firestore
        batch = fs_client.batch()
        max_id = last_id

        for r in rows:
            ts_str = r.get("timestamp", "")
            try:
                try:
                    dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S.%f")
                ts = dt.replace(tzinfo=BRT).astimezone(timezone.utc)
            except Exception:
                ts = datetime.now(tz=timezone.utc)

            doc_id = f"{r['ClOrderID']}_{r['OrderStatus']}"
            doc_ref = fs_client.collection(collection).document(doc_id)
            batch.set(doc_ref, {
                "AccountID":   str(r["AccountID"]),
                "ClOrderID":   r["ClOrderID"],
                "OrderStatus": r["OrderStatus"],
                "TextMessage": r["TextMessage"] or "",
                "timestamp":   ts,
                "ticker":      r["ticker"],
                "order_type":  int(r["order_type"]),
                "price":       float(r["price"]),
                "quantity":    int(r["quantity"]),
                "latency_ms":  float(r["latency_ms"]),
            }, merge=False)

            max_id = max(max_id, r["id"])

        batch.commit()

        # 4. Atualiza o ponteiro somente após o commit bem-sucedido
        cursor.execute(
            "UPDATE firestore_sync_state SET last_synced_id = ? WHERE id = 1",
            (max_id,)
        )
        sqlite_conn.commit()

        print(f"Firestore sync: {len(rows)} registro(s) enviado(s) (até id={max_id}).")
        return len(rows)

    except Exception as e:
        print(f"Erro ao sincronizar com Firestore: {e}")
        return 0
