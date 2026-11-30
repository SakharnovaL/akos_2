import socket
import threading                                                                                #для создания параллельных потоков

dis_port = range(55555, 55565)                                                                  #для одновременной работы сразу нескольких серверов
p2p_port = range(55566, 55576)                                                                  #для болталки клиентов без сервера

def find_server(timeout=3.0):
    upd_sok = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)                                  #создаем неблокирующий upd сокет, чтоб клиент мог находить наш сервер
    upd_sok.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)                               #SO_BROADCAST широковещательная рассылка
    upd_sok.settimeout(timeout)                                                                 #если через 3 секунды нам никто не ответит, ошибка времени ожидания
    servers = []                                                                                #список серверов, доступных для подключения
    try:
        mes = 'who_server'.encode('utf-8')                                                      #кодируем сообщение
        for port in dis_port:                                                                   #отправляем сообщение сразу на все 10 портов
            try:
                upd_sok.sendto(mes, ("255.255.255.255", port))                                  #отправляем его по широковещательному адресу, чтоб серевр его точно увидел
            except OSError:
                pass
        while True:
            try:
                data, ser_adr = upd_sok.recvfrom(1024)                                          #замораживаем клиента пока сервер нам не ответит
                mess = data.decode('utf-8').strip()
                if mess.startswith('i_server'):                                                 #если нам реально ответил сервер
                    tcp_port = int(mess.split(':')[1])
                    server_ip = ser_adr[0]
                    servers.append((server_ip, tcp_port))                                       #добавляем в список найденый сервер
            except socket.timeout:                                                              #если долго ждем ответ
                break 
        if not servers:
            raise RuntimeError('сервер не найден. убедитесь, что server.py запущен и устройства находятся в одной сети')
        elif len(servers) == 1:
            return servers[0]
        else:
            servers.sort()
            print('найдено несколько серверов:')
            for ind, (ip, port) in enumerate(servers, start=1):
                print(f'{ind}. {ip}:{port}')
            choise = int(input('выберите сервер: ')) - 1
            return servers[choise]
    finally:
        upd_sok.close()

#режим работы 1: общение клиента с сервром
def run_ping_mode():
    host, port = find_server()
    connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.connect((host, port))
    try: 
        connection.sendall('mode:ping'.encode('utf-8'))                                         #отправляем сообщение с выбранным режимом
        connection.settimeout(2.0)                                                              #ставим таймер, чтоб программа не ложилась, когда пользователь ввел не ping
        if connection.recv(1024) != b'ready':                                                   #если с сервера не пришло сообщение ready, то обрубаем все
            raise RuntimeError('сервер не подтвердил режим работы')
        
        while True:
            outgoing_message = input(f"{COLOR_MY}Введите SMS (Enter - выход): {COLOR_RESET}")   #состояние 1 с диаграммы
            if not outgoing_message:                                                            #если реально ничего не ввели, клиент отключается от сервера
                print(f'{COLOR_SERVER}[Система]: Вы вышли из режима Ping-Pong{COLOR_RESET}')
                break

            connection.sendall(outgoing_message.encode('utf-8'))                                #sendall() отправит точно все сообщение
            try:                                                                                #состояние 2 с диаграммы
                income_message = connection.recv(1024)                                          #усыпляем клиента в ожидании ответа от сервера
                if not income_message:                                                          #сервер не прислал ответ и отключил клиента от себя
                    print(f'{COLOR_ERR}[Ошибка]: Сервер не прислал ответ и отключился{COLOR_RESET}')
                    break

                replay = income_message.decode('utf8').lower().strip()
                if replay == 'pong':                                                            #состояние 3 с диаграммы  
                    print(f'{COLOR_OTHER}Сервер ответил: {income_message.decode("utf8")}{COLOR_RESET}')
                else:                                                                           #cостояние 4 с диаграммы. если вернулось не pong, тк мы отправили не ping, то ошибка
                    print(f'{COLOR_ERR}Ошибка: неожиданный ответ "{replay}", ожидалось pong{COLOR_RESET}')
            except socket.timeout:
                print(f'{COLOR_ERR}Ошибка: сервер не ответил. Попробуйте снова.{COLOR_RESET}')
    except Exception as e:
        print(f"{COLOR_ERR}[Ошибка соединения]: {e}{COLOR_RESET}")
    finally:
        print(f"{COLOR_SERVER}[Система]: Соединение с сервером закрыто.{COLOR_RESET}")  
        connection.close()                                                                      #закрываем соединение


COLOR_RESET = '\033[0m'
COLOR_MY = '\033[92m'      # Зеленый (для своих сообщений, если понадобится)
COLOR_SERVER = '\033[93m'  # Желтый (для системных сообщений)
COLOR_OTHER = '\033[96m'   # Голубой (для чужих сообщений)
COLOR_ERR = '\033[91m'     # Красный (для ошибок)

def clean_line():
    #стирает текущую строку ввода, чтобы напечатать сообщение поверх
    print('\r' + ' ' * 80 + '\r', end='')

#режим работы 2: общение клиентов друг с другом через сервер
def receive_from_server(connection):                                                            #печатает входящии сообщения с сервера, не мешая нам вводить свои
    while True:
        try:
            income_mes = connection.recv(1024)
            if not income_mes:                                                                  #проверяет не прислаи нам пустую строчку, что является сигналом закрытия сервера
                clean_line()
                print(f'{COLOR_ERR}Сервер закрыл соединение{COLOR_RESET}')
                break
            
            message = income_mes.decode("utf-8").strip()
            
            #очищаем строку, печатаем сообщение и возвращаем приглашение "вы: "
            clean_line()
            if "присоединился" in message or "покинул" in message:
                print(f'{COLOR_SERVER}[{message}]{COLOR_RESET}')
            else:
                print(f'{COLOR_OTHER}{message}{COLOR_RESET}')

            print('вы: ', end='', flush=True)
            
        except OSError:
            break

def run_server_chat_mode():
    host, port = find_server()
    connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    connection.connect((host, port))
    try:
        connection.sendall('mode:chat'.encode('utf-8'))                                         #отправляем сообщение с выбранным режимом
        if connection.recv(1024) != b'ready':                                                   #если с сервера не пришло сообщение ready, то обрубаем все
            raise RuntimeError('сервер не подтвердил режим работы')
        print(f'вы вошли в общий чат через сервер ({host}:{port}). пустая строка - выход из чата')
        threading.Thread(target=receive_from_server, args=(connection,), daemon=True).start()   #этот монстр запускает функцию receive_from_server в фоновом потоке, чтоб мы могли как писать сообщения. та ки принимать сообщения с сервера. threading.Thread создает объект нового фонового потока, target показывает конкретно какую функцию надо выполнять, args передет аргументы в функцию, daemon деалет поток фоновым
        while True:
            outgoing_mes = input('вы: ')
            if not outgoing_mes:                                                                #если оставим стороку пустой - выход
                print('выход из чата')
                break
            connection.sendall(outgoing_mes.encode('utf-8'))
    finally:
        connection.close()

#режим работы 3: общение клиентов друг с другом без сервера
def listen_p2p(sock, my_port):                                                                  #полчаем сообщения от других клиентов
    while True:
        try:
            data, adr = sock.recvfrom(1024)
            if adr[1] != my_port:                                                               #если не свое сообщение
                income_mes = data.decode('utf-8').strip()
                if income_mes:
                    clean_line()
                    if "присоединился" in income_mes or "покинул" in income_mes:
                        print(f'{COLOR_SERVER}[{income_mes}]{COLOR_RESET}')
                    else:
                        print(f'{COLOR_OTHER}{adr[1]}: {income_mes}{COLOR_RESET}')
                    print('вы: ', end='', flush=True)
        except ConnectionResetError:                                                            #чтоб на винде все нормальн работало, тк она когда видит неподключенные порты сразу в ошибку выпадает
            continue
        except OSError:
            break

def p2p_boardcats(sock, my_port, mes):                                                          #вывод красивого сообщения на экран, чтоб много раз одно и тоже не писать
    mes_bytes = mes.encode('utf-8')
    for port in p2p_port:
        if port != my_port:
            try:
                sock.sendto(mes_bytes, ("255.255.255.255", port))
            except OSError:
                pass

def run_p2p_chat_mode():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)                                     #подключаемся через интернет и udp порт
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)                                  #разрешаем оправлять на широковещательные пакеты
    my_port = None
    for port in p2p_port:
        try:
            sock.bind(("0.0.0.0", port))                                                        #пытаемся занять порт
            my_port = port
            break
        except OSError:
            continue
    if my_port is None:
        sock.close()
        raise RuntimeError('порты (55566 - 55576) заняты')
    print(f'чат без сервера. ваш порт: {my_port}. Enter или пустая строка выход из чата')
    threading.Thread(target=listen_p2p, args=(sock, my_port), daemon=True).start()              #этот монстр запускает функцию receive_from_server в фоновом потоке, чтоб мы могли как писать сообщения. та ки принимать сообщения с сервера. threading.Thread создает объект нового фонового потока, target показывает конкретно какую функцию надо выполнять, args передет аргументы в функцию, daemon деалет поток фоновым
    p2p_boardcats(sock, my_port, 'присоединился к чату')
    try:
        while True:
            outgoing_mes = input('вы: ')
            if not outgoing_mes:                                                                #если оставим стороку пустой - выход
                print('выход из чата')
                break
            p2p_boardcats(sock, my_port, outgoing_mes)
    finally:
        p2p_boardcats(sock, my_port, 'покинул чат')
        sock.close()

if __name__ == "__main__":
    try:
        while True:
            print(f"{COLOR_MY}МЕССЕНДЖЕР (ВЫБОР РЕЖИМА){COLOR_RESET}")
            print("  0. Завершить работу клиента")
            print("  1. Общение клиента с сервером (Ping-Pong)")
            print("  2. Общий чат через сервер")
            print("  3. Прямой P2P чат (без сервера)")

            mode = input("Ваш выбор: ").strip()

            if mode == '0':
                print(f"{COLOR_SERVER}Завершение работы... До встречи!{COLOR_RESET}")
                break
            elif mode == '1':
                run_ping_mode()
            elif mode == '2':
                run_server_chat_mode()
            elif mode == '3':
                run_p2p_chat_mode()
            else:
                print(f'{COLOR_ERR}Режима под таким номером не существует. Попробуйте еще раз.{COLOR_RESET}')
    except KeyboardInterrupt:
        print(f'\n{COLOR_SERVER}Программа завершена (Ctrl+C){COLOR_RESET}')
    except Exception as err:
        print(f"{COLOR_ERR}Не удалось запустить клиент: {err}{COLOR_RESET}")