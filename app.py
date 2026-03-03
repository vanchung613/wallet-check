"""
ARC Testnet — Early Wallet Checker
Flask + Web3.py Backend
"""

from flask import Flask, request, jsonify, send_file
from web3 import Web3
import requests
import os

app = Flask(__name__)

# ─── ARC Testnet Config ───
RPC_URL = "https://rpc.testnet.arc.network"
CHAIN_ID = 5042002
EXPLORER = "https://testnet.arcscan.app"
BLOCKSCOUT_API = f"{EXPLORER}/api"

# Connect to ARC Testnet via Web3
w3 = Web3(Web3.HTTPProvider(RPC_URL))


@app.route("/")
def index():
    return send_file("index.html")


@app.route("/api/check")
def check_wallet():
    address = request.args.get("address", "").strip()

    # Validate address
    if not address or not Web3.is_address(address):
        return jsonify({"error": "Invalid EVM address"}), 400

    address = Web3.to_checksum_address(address)

    try:
        # ─── Web3.py On-Chain Queries ───
        balance_wei = w3.eth.get_balance(address)
        balance = w3.from_wei(balance_wei, "ether")
        tx_count = w3.eth.get_transaction_count(address)
        code = w3.eth.get_code(address)
        is_contract = len(code) > 0
        current_block = w3.eth.block_number

        # ─── Blockscout API: Get First Transaction ───
        first_tx = None
        first_tx_date = None
        first_tx_hash = None
        first_tx_block = None

        try:
            # Get earliest transaction from Blockscout
            resp = requests.get(
                BLOCKSCOUT_API,
                params={
                    "module": "account",
                    "action": "txlist",
                    "address": address,
                    "startblock": "0",
                    "endblock": "99999999",
                    "page": "1",
                    "offset": "1",
                    "sort": "asc",
                },
                timeout=10,
            )
            data = resp.json()

            if data.get("status") == "1" and data.get("result"):
                tx = data["result"][0]
                first_tx_hash = tx.get("hash", "")
                first_tx_block = int(tx.get("blockNumber", 0))
                timestamp = int(tx.get("timeStamp", 0))

                if timestamp > 0:
                    from datetime import datetime, timezone

                    first_tx_date = datetime.fromtimestamp(
                        timestamp, tz=timezone.utc
                    ).strftime("%Y-%m-%d %H:%M:%S UTC")
                    first_tx = timestamp
        except Exception as e:
            print(f"Blockscout API error: {e}")

        # ─── Earliness Calculation ───
        # Based on first tx block relative to current block
        earliness_pct = 0
        if first_tx_block and current_block > 0:
            # Lower block number = earlier adopter
            earliness_pct = max(
                0, min(100, int((1 - first_tx_block / current_block) * 100))
            )

        return jsonify(
            {
                "address": address,
                "balance": str(round(float(balance), 6)),
                "txCount": tx_count,
                "isContract": is_contract,
                "currentBlock": current_block,
                "firstTxHash": first_tx_hash,
                "firstTxBlock": first_tx_block,
                "firstTxDate": first_tx_date,
                "firstTxTimestamp": first_tx,
                "earlinessPct": earliness_pct,
                "explorer": f"{EXPLORER}/address/{address}",
            }
        )

    except Exception as e:
        return jsonify({"error": f"RPC Error: {str(e)}"}), 500


if __name__ == "__main__":
    print("\n  ARC Early Wallet Checker")
    print(f"  Connected to ARC Testnet: {w3.is_connected()}")
    print(f"  http://localhost:5000\n")
    app.run(debug=True, port=5000)
