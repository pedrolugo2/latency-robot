from ctypes import *
import struct
from datetime import *
import time
from datetime import datetime
from helpers import *
from profitTypes import *
from profit_dll import *
from configRobot import *
import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate("brokerlatency-firebase-adminsdk-fbsvc-974b4ee1b2.json")
firebase_admin.initialize_app(cred)
fs_client = firestore.client()

profit_dll = initializeDll("./DLLs/Win64/ProfitDLL.dll")
_t1_per_order: dict = {}   # LocalOrderID -> perf_counter at send time
_t_last_recv: float = 0.0  # perf_counter at last orderCallback invocation
db_connection = None

def printOrder(title:str, orderId: TConnectorOrderIdentifier, latency: float = 0):
    db_connection = create_connection("latency_database.db")
    order = TConnectorOrderOut(
        Version=0,
        OrderID=orderId
    )

    ret = profit_dll.GetOrderDetails(byref(order))
    if not evalDllReturn("GetOrderDetails-1", ret):
        return

    order.AssetID.Ticker   = ' ' * order.AssetID.TickerLength
    order.AssetID.Exchange = ' ' * order.AssetID.ExchangeLength
    order.TextMessage      = ' ' * order.TextMessageLength

    ret = profit_dll.GetOrderDetails(byref(order))

    if not evalDllReturn("GetOrderDetails-2", ret):
        return
    print('{0}: {1} | {2} | {3} | {4} | {5} | {6} | {7} | {8} | {9} | {10} | {11}ms'.format(title,
        order.AssetID.Ticker,
        order.TradedQuantity,
        order.OrderSide,
        order.Price,
        order.AccountID.AccountID,
        order.AccountID.SubAccountID,
        order.OrderID.ClOrderID,
        orderStatusToString(order.OrderStatus),
        systemtime_to_datetime(order.LastUpdate),
        order.TextMessage,
        latency
    ))
    log_latency(conn=db_connection,
                AccountID=order.AccountID.AccountID,
                ClOrderID=order.OrderID.ClOrderID,
                OrderStatus=orderStatusToString(order.OrderStatus),
                TextMessage=order.TextMessage,
                ticker=order.AssetID.Ticker,
                order_type=order.OrderSide,
                price=order.Price,
                quantity=order.TradedQuantity,
                latency_ms=latency)
    db_connection.close()
    return

@WINFUNCTYPE(None, c_int32, c_int32)
def stateCallback(nType, nResult):
    global bAtivo
    global bMarketConnected
    global bConnectado

    nConnStateType = nType
    result = nResult

    if nConnStateType == 0: # notificacoes de login
        if result == 0:
            bConnectado = True
            print("Login: conectado")
        else :
            bConnectado = False
            print('Login: ' + str(result))
    elif nConnStateType == 1:
        if result == 5:
            print("Broker: Conectado.")
        elif result > 2:
            print("Broker: Sem conexão com corretora.")
        else:
            print("Broker: Sem conexão com servidores (" + str(result) + ")")

    elif nConnStateType == 2:  # notificacoes de login no Market
        if result == 4:
            print("Market: Conectado" )
            bMarketConnected = True
        else:
            print("Market: " + str(result))
            bMarketConnected = False

    elif nConnStateType == 3: # notificacoes de login
        if result == 0:
            print("Ativação: OK")
            bAtivo = True
        else:
            print("Ativação: " + str(result))
            bAtivo = False

    if bMarketConnected and bAtivo and bConnectado:
        print("Serviços Conectados")

    return

@WINFUNCTYPE(None, TAssetID, c_int)
def progressCallBack(assetId, nProgress):
    print(assetId.ticker + ' | Progress | ' + str(nProgress))
    return

@WINFUNCTYPE(None, c_int, c_wchar_p, c_wchar_p, c_wchar_p)
def accountCallback(nCorretora, corretoraNomeCompleto, accountID, nomeTitular):
    print("Conta | " + accountID + ' - ' + nomeTitular + ' | Corretora ' + str(nCorretora) + ' - ' + corretoraNomeCompleto)
    return

@WINFUNCTYPE(None, TAssetID, c_int, c_int, c_int, c_int, c_int, c_double, POINTER(c_int), POINTER(c_int))
def priceBookCallback(assetId, nAction, nPosition, Side, nQtd, nCount, sPrice, pArraySell, pArrayBuy):
    if pArraySell is not None:
        print("todo - priceBookCallBack")
    return


@WINFUNCTYPE(None, TConnectorAssetIdentifier, c_size_t, c_uint)
def tradeCallback(assetId, pTrade, flags):
    is_edit = bool(flags & 1)

    trade = TConnectorTrade(Version=0)

    if profit_dll.TranslateTrade(pTrade, byref(trade)):
        print(f'{assetId.Ticker} | Trade | {trade.Price} | {trade.Quantity} | Edit={is_edit}')

    pass


@WINFUNCTYPE(None, TAssetID, c_double, c_int, c_int)
def tinyBookCallBack(assetId, price, qtd, side):
    global price_object
    if side == 0 :
        buy_price = price
    else :
        price_object = {"asset":assetId.ticker,"sell_price": price}
    return


@WINFUNCTYPE(None, TAssetID, c_wchar_p, c_double, c_double, c_double, c_double, c_double, c_double, c_double, c_double, c_double,
           c_double, c_int, c_int, c_int, c_int, c_int, c_int, c_int)
def newDailyCallback(assetID, date, sOpen, sHigh, sLow, sClose, sVol, sAjuste, sMaxLimit, sMinLimit, sVolBuyer,
                     sVolSeller, nQtd, nNegocios, nContratosOpen, nQtdBuyer, nQtdSeller, nNegBuyer, nNegSeller):
    return

price_array_sell = []
price_array_buy = []

def descript_offer_array_v2(offer_array):
    # le o cabeçalho da lista
    header = bytearray(offer_array[0:8])
    start = 0

    qtd_offer, pointer_size = struct.unpack('ii', header[start : start+8])
    start += 8

    # sabendo o tamanho do array, e o tamanho do pacote, podemos ler diramente o rodapé
    trailer = bytearray(offer_array[start + (qtd_offer * 53):pointer_size])
    flags = struct.unpack('I', trailer[0:4])[0]

    is_last = bool(flags & 1)

    print(f"OfferBook: Qtd: {qtd_offer} | Size: {pointer_size} | Last: {is_last}")

    # tendo a quantidade, podemos ler as ofertas
    offer_list = []
    frame = bytearray(offer_array[8 : 8 + (qtd_offer * 53)])

    start = 0
    for i in range(qtd_offer):
        price, qtd, agent, offer_id, date_length = struct.unpack('=dqiqH', frame[start:start+30])
        start += 30

        date_str = struct.unpack(f'{date_length}s', frame[start:start+date_length])[0].decode('ansi')
        start += date_length

        date = datetime.strptime(date_str, "%d/%m/%Y %H:%M:%S.%f")

        offer_list.append([price, qtd, agent, offer_id, date])

    return offer_list

@WINFUNCTYPE(None, TAssetID, c_int, c_int, c_int, c_int, c_int, c_longlong, c_double, c_int, c_int, c_int, c_int, c_int,
           c_wchar_p, POINTER(c_ubyte), POINTER(c_ubyte))
def offerBookCallbackV2(assetId, nAction, nPosition, Side, nQtd, nAgent, nOfferID, sPrice, bHasPrice,
                      bHasQtd, bHasDate, bHasOfferID, bHasAgent, date, pArraySell, pArrayBuy):
    global price_array_buy
    global price_array_sell

    if bool(pArraySell):
        price_array_sell = descript_offer_array_v2(pArraySell)

    if bool(pArrayBuy):
        price_array_buy = descript_offer_array_v2(pArrayBuy)

    if Side == 0:
        lst_book = price_array_buy
    else:
        lst_book = price_array_sell

    if lst_book and 0 <= nPosition <= len(lst_book):
        if nAction == 0:
            group = [sPrice, nQtd, nAgent]
            idx = len(lst_book)-nPosition
            lst_book.insert(idx, group)
        elif nAction == 1:
            group = lst_book[-nPosition - 1]
            group[1] = group[1] + nQtd
            group[2] = group[2] + nAgent
        elif nAction == 2:
            del lst_book[-nPosition - 1]
        elif nAction == 3:
            del lst_book[-nPosition - 1:]
        print(price_array_buy, price_array_sell)
    return price_array_buy, price_array_sell


@WINFUNCTYPE(None, TAssetID, c_wchar_p)
def assetListCallback(assetId, strName):
    print ("assetListCallback Ticker=" + str(assetId.ticker) + " Name=" + str(strName))
    return

@WINFUNCTYPE(None, TAssetID, c_double, c_wchar_p, c_wchar_p, c_wchar_p, c_wchar_p, c_wchar_p, c_uint, c_double)
def adjustHistoryCallbackV2(assetId, value, strType, strObserv, dtAjuste, dtDelib, dtPagamento, nFlags, dMult):
    print("todo - adjustHistoryCallbackV2")
    return

@WINFUNCTYPE(None, TAssetID, c_wchar_p, c_wchar_p, c_int, c_int, c_int, c_int, c_int, c_double, c_double, c_wchar_p, c_wchar_p)
def assetListInfoCallback(assetId, strName, strDescription, iMinOrdQtd, iMaxOrdQtd, iLote, iSecurityType, iSecuritySubType, dMinPriceInc, dContractMult, strValidDate, strISIN):
    print('TAssetListInfoCallback = Ticker: ' + str(assetId.ticker) +
          'Name: ' + str(strName) +
          'Descrição: ' + str(strDescription))
    return

@WINFUNCTYPE(None, TAssetID, c_wchar_p, c_wchar_p, c_int, c_int, c_int, c_int, c_int, c_double, c_double, c_wchar_p, c_wchar_p, c_wchar_p, c_wchar_p, c_wchar_p)
def assetListInfoCallbackV2(assetId, strName, strDescription, iMinOrdQtd, iMaxOrdQtd, iLote, iSecurityType, iSecuritySubType, dMinPriceInc, dContractMult, strValidDate, strISIN, strSetor, strSubSetor, strSegmento):
    print('TAssetListInfoCallbackV2 = Ticker: ' + str(assetId.ticker) +
          'Name: ' + str(strName) +
          'Descrição: ' + str(strDescription) +
          'Setor: ' + str(strSetor))
    return

@WINFUNCTYPE(None, TConnectorOrderIdentifier)
def orderCallback(orderId : TConnectorOrderIdentifier):
    global _t_last_recv
    t2 = time.perf_counter()
    latency = round((t2 - _t_last_recv) * 1000, 2)
    latency = None if latency > 10e3 else latency
    _t_last_recv = t2
    printOrder("OrderCallback", orderId, latency)

@WINFUNCTYPE(c_bool, POINTER(TConnectorOrder), c_long)
def PrintEnumOrders(order_ptr, param):
    order = order_ptr.contents
    return True

@WINFUNCTYPE(None, TConnectorAccountIdentifier)
def orderHistoryCallback(accountId : TConnectorAccountIdentifier):
    profit_dll.EnumerateAllOrders(byref(accountId), 0, 0, TConnectorEnumerateOrdersProc(PrintEnumOrders))

@WINFUNCTYPE(None, TConnectorAssetIdentifier)
def invalidAssetCallback(assetID : TConnectorAssetIdentifier):
    print("invalidAssetCallback: " + assetID.Ticker)

@WINFUNCTYPE(None, TConnectorAccountIdentifier, TConnectorAssetIdentifier, c_long)
def getAssetsPositionCallback(accountId : TConnectorAccountIdentifier, asset : TConnectorAssetIdentifier, LastEvent : c_long):
    print("\n")

@WINFUNCTYPE(None, c_int, c_int)
def BrokerAccountListChangedCallback(BrokerID, HasChange):
    count_return = profit_dll.GetAccountCountByBroker(int(BrokerID))

    if IsErrorCode(count_return):
        print("BrokerAccountListChangedCallback {0} | Error={1}".format(
            BrokerID,
            NResultToString(count_return)
        ))
    else:
        print("BrokerAccountListChangedCallback {0} | Count={1}".format(
            BrokerID,
            count_return
        ))

@WINFUNCTYPE(None, TConnectorAccountIdentifier)
def BrokerSubAccountListChangedCallback(accountId : TConnectorAccountIdentifier):
    count_return = profit_dll.GetSubAccountCount(accountId)

    if IsErrorCode(count_return):
        print("BrokerSubAccountListChangedCallback {0} | Account: {1} | Error={2}".format(
            accountId.BrokerID,
            accountId.AccountID,
            NResultToString(count_return)
        ))
    else:
        print("BrokerSubAccountListChangedCallback {0} | Account: {1} | Count={2}".format(
            accountId.BrokerID,
            accountId.AccountID,
            count_return
        ))

def wait_login():
    global bMarketConnected
    global bAtivo

    bWaiting = True
    while bWaiting:
        if bMarketConnected:
            print("DLL Conected")
            bWaiting = False
    print('stop waiting')

def subscribeTicker(asset, bolsa):
    result = profit_dll.SubscribeTicker(c_wchar_p(asset), c_wchar_p(bolsa))
    print (f"SubscribeTicker {asset}: " + str(result))

def unsubscribeTicker(asset, bolsa):
    result = profit_dll.UnsubscribeTicker(c_wchar_p(asset), c_wchar_p(bolsa))
    print ("UnsubscribeTicker: " + str(result))

def dllStart():
    try:
        key = "138460028440327306"
        user = "pedrolugo2+toro@gmail.com"
        password = "0rI76Hk0@"

        bRoteamento = True

        if bRoteamento:
            result = profit_dll.DLLInitializeLogin(c_wchar_p(key), c_wchar_p(user), c_wchar_p(password), stateCallback, None, None, accountCallback,
                                              None, newDailyCallback, priceBookCallback,
                                              None, None, progressCallBack, tinyBookCallBack)
        else:
            result = profit_dll.DLLInitializeMarketLogin(c_wchar_p(key), c_wchar_p(user), c_wchar_p(password), stateCallback, None, newDailyCallback, priceBookCallback,
                                                 None, None, progressCallBack, tinyBookCallBack)

        profit_dll.SetAssetListCallback(assetListCallback)
        profit_dll.SetAdjustHistoryCallbackV2(adjustHistoryCallbackV2)
        profit_dll.SetAssetListInfoCallback(assetListInfoCallback)
        profit_dll.SetAssetListInfoCallbackV2(assetListInfoCallbackV2)
        profit_dll.SetOfferBookCallbackV2(offerBookCallbackV2)
        profit_dll.SetOrderCallback(orderCallback)
        profit_dll.SetOrderHistoryCallback(orderHistoryCallback)
        profit_dll.SetInvalidTickerCallback(invalidAssetCallback)
        profit_dll.SetTradeCallbackV2(tradeCallback)
        profit_dll.SetAssetPositionListCallback(getAssetsPositionCallback)

        profit_dll.SetBrokerAccountListChangedCallback(BrokerAccountListChangedCallback)
        profit_dll.SetBrokerSubAccountListChangedCallback(BrokerSubAccountListChangedCallback)

        print('DLLInitialize: ' + str(result))
        wait_login()
        resDT = profit_dll.SetDayTrade(c_int(1))
        resDT = NResultToString(resDT)
        print(f'Resultado Daytrade: {resDT}')

    except Exception as e:
        print(str(e))


gOrders = {}

def buyStopOrder(price, brokerId, accountId, rotPassword):
    ticker = currentTicker
    exchange = "F"
    amount = QUANTIDADE_CONTRATOS

    send_order = TConnectorSendOrder(
        Version = 1,
        Password = rotPassword,
        OrderType = TConnectorOrderType.Limit.value,
        OrderSide = TConnectorOrderSide.Buy.value,
        Price = price,
        StopPrice = -1,
        Quantity = amount
    )
    send_order.AccountID = TConnectorAccountIdentifier(
        Version=0,
        BrokerID=brokerId,
        AccountID=accountId,
        SubAccountID=None,
        Reserved=0
    )
    send_order.AssetID = TConnectorAssetIdentifier(
        Version=0,
        Ticker=ticker,
        Exchange=exchange,
        FeedType=0
    )

    profitID = profit_dll.SendOrder(byref(send_order))

    if evalDllReturn("SendOrder", profitID):
        _t1_per_order[profitID] = time.perf_counter()
        print("ProfitID: " + str(profitID))

def cancelAllOrders(brokerId, accountId, rotPassword):
    cancel_order = TConnectorCancelAllOrders(
        Version=0,
        Password=rotPassword
    )
    cancel_order.AccountID = TConnectorAccountIdentifier(
        Version=0,
        BrokerID=brokerId,
        AccountID=accountId,
        SubAccountID=None,
        Reserved=0
    )

    ret = profit_dll.SendCancelAllOrdersV2(byref(cancel_order))
    evalDllReturn('SendCancelAllOrdersV2', ret)

def getAccountDetails(accountId : TConnectorAccountIdentifier) -> TConnectorTradingAccountOut:
    account = TConnectorTradingAccountOut(
        Version=1,
        AccountID=accountId
    )

    if (profit_dll.GetAccountDetails(byref(account)) != NL_OK):
        return None

    account.BrokerName = ' ' * account.BrokerNameLength
    account.OwnerName = ' ' * account.OwnerNameLength
    account.SubOwnerName = ' ' * account.SubOwnerNameLength

    if (profit_dll.GetAccountDetails(byref(account)) != NL_OK):
        return None

    return account

def getAccount():
    count = profit_dll.GetAccountCount()
    accountIDs = (TConnectorAccountIdentifierOut * count)()
    count = profit_dll.GetAccounts(0, 0, count, accountIDs)

    for i in range(count):
        accountID = TConnectorAccountIdentifier(
            Version=0,
            BrokerID=accountIDs[i].BrokerID,
            AccountID=accountIDs[i].AccountID
        )

        account = getAccountDetails(accountID)

        if account:
            print("GetAccount: {0} | {1} | {2} | Type={3}".format(
                accountID.BrokerID,
                accountID.AccountID,
                account.OwnerName,
                account.AccountType
            ))

            subCount = profit_dll.GetSubAccountCount(accountID)
            if subCount > 0:
                subAccountIDs = (TConnectorAccountIdentifierOut * subCount)()
                subCount = profit_dll.GetSubAccounts(accountID, 0, 0, subCount, subAccountIDs)

                for j in range(subCount):
                    subAccountID = TConnectorAccountIdentifier(
                        Version=0,
                        BrokerID=subAccountIDs[j].BrokerID,
                        AccountID=subAccountIDs[j].AccountID,
                        SubAccountID=subAccountIDs[j].SubAccountID
                    )

                    subAccount = getAccountDetails(subAccountID)

                    if account:
                        print("GetAccount-Sub: {0} | {1}-{2} | {3} | Type={4}".format(
                            subAccountID.BrokerID,
                            subAccountID.AccountID,
                            subAccountID.SubAccountID,
                            subAccount.SubOwnerName,
                            subAccount.AccountType
                        ))

def wait_until_next_interval(interval_minutes=5):
    now = datetime.now()
    next_minute = (now.minute // interval_minutes + 1) * interval_minutes
    next_time = now.replace(second=0, microsecond=0)
    print("Waiting until next interval at {:02d}:{:02d}".format(next_time.hour, next_minute if next_minute < 60 else 0))
    if next_minute == 60:
        next_time = next_time.replace(minute=0) + timedelta(hours=1)
    else:
        next_time = next_time.replace(minute=next_minute)

    sleep_seconds = (next_time - now).total_seconds()
    time.sleep(sleep_seconds)
    return next_time

def get_current_win_ticker(reference_date=None):
    # Apenas meses pares possuem vencimento de WIN
    MONTH_CODES = {
        2:  'G',  # Fevereiro
        4:  'J',  # Abril
        6:  'M',  # Junho
        8:  'Q',  # Agosto
        10: 'V',  # Outubro
        12: 'Z',  # Dezembro
    }

    if reference_date is None:
        reference_date = datetime.now().date()
    elif isinstance(reference_date, datetime):
        reference_date = reference_date.date()

    def expiry_date(year, month):
        from datetime import date as _date, timedelta as _td
        fifteenth = _date(year, month, 15)
        # weekday(): 0=Seg ... 2=Qua ... 6=Dom
        offset = 2 - fifteenth.weekday()
        if offset < -3:
            offset += 7
        return fifteenth + _td(days=offset)

    month = reference_date.month
    year = reference_date.year

    # Avança para o próximo mês par se estiver em mês ímpar
    if month % 2 != 0:
        month += 1

    # Se já passou o vencimento deste mês par, avança para o próximo
    if reference_date > expiry_date(year, month):
        month += 2
        if month > 12:
            month -= 12
            year += 1

    return f"WIN{MONTH_CODES[month]}{str(year)[-2:]}"

def is_trading_time():
    now = datetime.now()

    if now.weekday() >= 5:  # Sábado ou Domingo
        return False

    current_time = now.time()
    start_time = datetime.strptime("08:55", "%H:%M").time()
    end_time = datetime.strptime("18:00", "%H:%M").time()

    return start_time <= current_time <= end_time

if __name__ == '__main__':
    dllStart()
    getAccount()
    while True:
        if not is_trading_time():
            print(f"⏸️ Fora do horário de trading ({datetime.now().strftime('%H:%M:%S')})")
            time.sleep(60)
            currentTicker = get_current_win_ticker()
            print(f"Ticker: {currentTicker}")
            continue
        currentTicker = get_current_win_ticker()
        print(f"Current Ticker: {currentTicker}")
        next_time = wait_until_next_interval(2)
        subscribeTicker(currentTicker, "F")
        time.sleep(5)
        # for broker in brokers_list:
        for broker in get_shuffled_brokers():
            ID_CORRETORA = broker["id"]
            CONTA_PRINCIPAL = broker["main_account"]
            SENHA_ROTEAMENTO = broker["routing_password"]
            price_to_buy = price_object["sell_price"] - 10000
            broker_name = broker.get("name", str(ID_CORRETORA))
            print(f"\n{'='*60}")
            print(f"  >>> ENVIANDO ORDEM | CORRETORA: {broker_name.upper()} <<<")
            print(f"  Conta: {CONTA_PRINCIPAL} | Preço: {price_to_buy} | Horário: {datetime.now().strftime('%H:%M:%S.%f')[:-3]}")
            print(f"{'='*60}\n")
            buyStopOrder(price_to_buy, ID_CORRETORA, CONTA_PRINCIPAL, SENHA_ROTEAMENTO)
            time.sleep(1)
            cancelAllOrders(ID_CORRETORA, CONTA_PRINCIPAL, SENHA_ROTEAMENTO)
            time.sleep(1)
            print(f"\n### fim da ordem | {broker_name} ###\n")
        unsubscribeTicker(currentTicker, "F")
        conn = create_connection("latency_database.db")
        print(f"Conexão com o banco de dados estabelecida: {conn}")
        print("Sincronizando dados pendentes para o Firestore...")
        sync_pending_to_firestore(conn, fs_client)
        conn.close()
