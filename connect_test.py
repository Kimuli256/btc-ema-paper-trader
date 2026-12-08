import asyncio
import os
import traceback

from MetaRpcMT5 import MT5Account


async def main():
    try:
        user = int(os.environ["EXNESS_LOGIN"])
        password = os.environ["EXNESS_PASSWORD"]
        server_name = os.environ["EXNESS_SERVER"]
        api_key = os.environ["METARPC_API_KEY"]
        print("Secrets loaded. Key length:", len(api_key))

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
        print("Balance:", summary.account_balance, "Equity:", summary.account_equity)
    except Exception as e:
        print("FAILED:", type(e).__name__, str(e)[:300])
        traceback.print_exc()


asyncio.run(main())
