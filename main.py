"""
main.py - entry point.

    python main.py                 -> opens the graphical interface
    python main.py --cli data.csv  -> runs the analysis in the terminal
"""
import sys

import project as P


def run_cli(path):
    try:
        res = P.analyze(P.read_csv(path))
    except (ValueError, FileNotFoundError) as e:
        sys.exit(f"Error: {e}")
    P.print_report(res)
    print(f"\nTables and charts saved in: {P.Settings().out_dir}")


def main():
    args = sys.argv[1:]
    if args and args[0] == "--cli":
        run_cli(args[1] if len(args) > 1 else "data.csv")
        return
    try:
        from ui import App
    except ImportError:
        sys.exit("Tkinter is not available on this Python. "
                 "Use: python main.py --cli data.csv")
    App().mainloop()


if __name__ == "__main__":
    main()
