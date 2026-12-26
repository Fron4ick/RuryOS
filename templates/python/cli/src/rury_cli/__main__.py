"""Пример CLI-приложения на Python."""
import argparse


def main(argv=None):
    parser = argparse.ArgumentParser(prog="rury-cli", description="Пример CLI")
    parser.add_argument("name", help="имя для приветствия")
    args = parser.parse_args(argv)
    print(f"hello {args.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
