"""Entry point: build the service and serve requests."""

from app import api, settings


def main() -> None:
    service = api.create_service(catalog_path=settings.CATALOG_PATH)
    print(f"listening on {settings.HOST}:{settings.PORT}")
    service.serve()


if __name__ == "__main__":
    main()
