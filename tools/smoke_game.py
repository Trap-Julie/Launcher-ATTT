"""Opt-in live launch integration test. No input is sent to the game or desktop."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from attt.loader_ui import Loader,root
from attt.workspace import save, LOGS
from attt import launcher

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--launch-verified-copy",required=True,action="store_true")
    parser.add_argument("--extended",action="store_true")
    args = parser.parse_args()
    report_name = "test-extended.json" if args.extended else "test-lancement.json"
    window = root("ATTT Modloader • Test de lancement",1280,790)
    app = Loader(window)
    started = False
    def advance():
        global started
        if not app.future:
            if not started:
                started = True
                if not app.report or app.report["profile"]!="steam-23853469":
                    print("Profil non reconnu",flush=True)
                    window.quit()
                    return
                if args.extended:
                    from attt.preview import SEED
                    app.begin_launch(SEED.parent)
                else:
                    app.begin_launch()
            elif app.process is None:
                if hasattr(app,"observation"):
                    print(app.observation,flush=True)
                    save(LOGS/report_name,app.observation,LOGS)
                else:
                    print(app.state["text"],flush=True)
                window.quit()
                return
        window.after(500,advance)
    window.after(100,advance)
    window.mainloop()
    if app.process is not None:
        code = app.process.wait()
        save(LOGS/report_name,launcher.launch_observation(app.log,code),LOGS)
