import asyncio
import os

from MetaRpcMT5 import MT5Account


async def main():
    user = int(os.environ["EXNESS_LOGIN"])
    password = os.environ["EXNESS_PASSWORD"]
    server_name = os.environ["EXNESS_SERVER"]
    api_key = os.environ["METARPC_API_KEY"]

    account = MT5Account(
        user=user,
        password=password,
        grpc_server="mt5.mrpc.pro:443",
        api_key=api_key,
    )
    print("Connecting to MetaRPC...")
    await account.connect_by_server_name(
        server_name, base_chart_symbol="EURUSD", timeout_seconds=30
    )
    summary = await account.account_summary()
    print(f"Balance: {summary.account_balance}, Equity: {summary.account_equity}")


asyncio.run(main())
