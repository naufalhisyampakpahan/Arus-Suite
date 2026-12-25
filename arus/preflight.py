"""Check required modules before launch. Never downloads or changes packages."""
import importlib,sys
def main():
    failures=[]
    for name in ("numpy","vtk","h5py","tomlkit"):
        try:importlib.import_module(name)
        except Exception as e:failures.append(f"{name}: {e}")
    if failures:
        print("Dependensi inti belum siap / Required dependencies unavailable:")
        for msg in failures:print(" - "+msg)
        print("Windows: run Setup-Arus.bat once, or install requirements.txt in a trusted environment.")
        return 1
    print("Arus Studio: modul inti OK.")
    return 0
if __name__=="__main__":sys.exit(main())
