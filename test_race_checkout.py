"""Teste da race condition do checkout da Loja Estatica (estoque 1).

Por que na API e nao no navegador: o Flutter atual nao tem mais o
renderizador HTML (--web-renderer nao existe), so CanvasKit, e o
Playwright nao enxerga botoes desenhados em canvas. A corrida mora
no backend, entao o teste dispara dois checkouts simultaneos na API.

Uso (backend rodando em http://localhost:8000):
    python test_race_checkout.py                 # lista produtos/variantes
    python test_race_checkout.py <variant_id>    # roda o teste

O variant_id precisa ser de um produto com estoque 1 (confere no
painel admin antes). O teste cria pedidos de verdade no banco local
e consome a unidade: para rodar de novo, repoe o estoque no admin.

Veredito:
    PASSOU: so um checkout retornou 201, o outro 409 INSUFFICIENT_STOCK.
    FALHOU: os dois retornaram 201 (venda duplicada).
"""
import json
import sys
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "http://localhost:8000/api/v1"


def get_json(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.loads(r.read())


def post_checkout(customer, variant_id):
    body = json.dumps(
        {
            "customer_name": customer["name"],
            "customer_email": customer["email"],
            "items": [{"variant_id": variant_id, "quantity": 1}],
            "coupon_code": None,
        }
    ).encode()
    req = urllib.request.Request(
        BASE + "/store/checkout",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, {"detail": "sem corpo"}


def list_variants():
    data = get_json("/store/products")
    for p in data.get("items", []):
        for v in p.get("variants", []):
            print(f"{p['name']} | sku={v['sku']} | variant_id={v['id']}")


def main():
    if len(sys.argv) < 2:
        print("Produtos e variantes (confere o estoque 1 no painel admin):")
        list_variants()
        print("\nUso: python test_race_checkout.py <variant_id>")
        return
    variant_id = sys.argv[1]
    buyers = [
        {"name": "Comprador A", "email": "a@teste.com"},
        {"name": "Comprador B", "email": "b@teste.com"},
    ]
    barrier = threading.Barrier(2)

    def fire(buyer):
        try:
            barrier.wait(timeout=10)
            return post_checkout(buyer, variant_id)
        except Exception as e:
            return ("erro", {"detail": str(e)})

    print(f"Disparando 2 checkouts simultaneos, variant_id={variant_id}, qtd=1 ...")
    with ThreadPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(fire, buyers))
    created = []
    for buyer, (status, payload) in zip(buyers, results):
        order_id = payload.get("order", {}).get("id") if isinstance(payload, dict) else None
        print(f"{buyer['name']}: HTTP {status} | resposta={json.dumps(payload)[:300]}")
        if status == 201 and order_id:
            created.append(order_id)
    print(f"\nPedidos criados: {len(created)}")
    if len(created) == 1:
        print("PASSOU: so um pedido foi confirmado. A trava condicional segurou a corrida.")
    elif len(created) == 2:
        print("FALHOU: DOIS pedidos confirmados com estoque 1. Venda duplicada!")
        print("Pedidos:", created)
    else:
        print("INCONCLUSIVO: nenhum pedido confirmado. Olha o erro acima (o estoque era 1 mesmo?)")


if __name__ == "__main__":
    main()
