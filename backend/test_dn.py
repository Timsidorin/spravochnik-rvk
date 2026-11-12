import ssl
from ldap3 import Server, Connection, Tls, ALL, SUBTREE
from ldap3.core.exceptions import LDAPException

# Данные из вашего .env
HOST = "SRV-RODC-KNA-VM.RVK.local"
PASSWORD = r"{RvK!_KomS%_TruEc0nFF=RrEeAaDD}"
BASE_DN = "OU=Users,OU=_RVK-KOMS,DC=RVK,DC=local"

# Форматы логина для проверки
UPN_USER = "KNA.LDAP.PB@RVK.local"
NETBIOS_USER = r"RVK\KNA.LDAP.PB"

def test_connection(port, use_ssl, bind_user, label):
    print(f"\n--- Тест: {label} (Порт: {port}, SSL: {use_ssl}) ---")
    print(f"Пытаемся войти как: {bind_user}")
    
    tls = Tls(validate=ssl.CERT_NONE) if use_ssl else None
    
    try:
        server = Server(HOST, port=port, use_ssl=use_ssl, tls=tls, get_info=ALL, connect_timeout=5)
        conn = Connection(server, user=bind_user, password=PASSWORD, auto_bind=True)
        
        print("✅ УСПЕХ! Авторизация прошла успешно.")
        
        # Пробуем найти полный DN пользователя
        conn.search(
            search_base=BASE_DN,
            search_filter="(sAMAccountName=KNA.LDAP.PB)",
            search_scope=SUBTREE,
            attributes=["distinguishedName"]
        )
        
        if conn.entries:
            full_dn = conn.entries[0].distinguishedName.value
            print(f"🎯 ТОЧНЫЙ Bind DN для Zabbix: {full_dn}")
        else:
            print("⚠️ Поиск по Base DN не вернул результатов. Возможно Base DN указан неверно.")
            
        conn.unbind()
        return True, bind_user
        
    except LDAPException as e:
        print(f"❌ ОШИБКА: {e}")
        return False, None

print("=== НАЧАЛО ДИАГНОСТИКИ LDAP ===")

# 1. Тест обычного 389 порта + UPN
ok1, dn1 = test_connection(389, False, UPN_USER, "Порт 389 (Обычный LDAP) + UPN")

# 2. Тест обычного 389 порта + NetBIOS
ok2, dn2 = test_connection(389, False, NETBIOS_USER, "Порт 389 (Обычный LDAP) + NetBIOS")

# 3. Тест LDAPS 636 порта + UPN
ok3, dn3 = test_connection(636, True, UPN_USER, "Порт 636 (LDAPS) + UPN")

print("\n==========================================")
print("=== ИТОГИ ДЛЯ НАСТРОЙКИ ZABBIX ===")
print("==========================================")