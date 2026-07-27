import asyncio

from app.db.init_db import create_tables, seed_data


async def main() -> None:
    await create_tables()
    await seed_data()
    print("Banco criado e dados iniciais inseridos.")


if __name__ == "__main__":
    asyncio.run(main())
