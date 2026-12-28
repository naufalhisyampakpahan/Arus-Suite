// Runs only during setup. The two upstream archives are hash-verified by Inno.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Text;
internal static class Bootstrap {
    static string Q(string s) { return "\"" + s.Replace("\"", "\\\"") + "\""; }
    public static int Main(string[] args) {
        string root=AppDomain.CurrentDomain.BaseDirectory;
        string pending=Path.Combine(root,"runtime.pending");
        string runtime=Path.Combine(root,"runtime");
        string tools=Path.Combine(root,".tools");
        bool ownPending=false, ownTools=false;
        try {
            if(args.Length!=2) throw new ArgumentException("Setup archives are missing.");
            if(Directory.Exists(runtime)||Directory.Exists(pending)||Directory.Exists(tools))
                throw new IOException("Choose a new installation folder. Existing runtime and projects will not be overwritten.");
            DriveInfo drive=new DriveInfo(Path.GetPathRoot(root));
            if(drive.AvailableFreeSpace < 5L*1024*1024*1024)
                throw new IOException("At least 5 GB free space is required for runtime setup.");
            Directory.CreateDirectory(pending); ownPending=true;
            Directory.CreateDirectory(tools); ownTools=true;
            Console.WriteLine("Preparing verified application-local Python 3.12...");
            ZipFile.ExtractToDirectory(args[0],pending);
            string site=Path.Combine(pending,"Lib","site-packages");
            Directory.CreateDirectory(site);
            ZipFile.ExtractToDirectory(args[1],site);
            File.WriteAllText(Path.Combine(pending,"python312._pth"),"python312.zip\n.\nLib/site-packages\n..\nimport site\n",Encoding.ASCII);
            var psi=new ProcessStartInfo(Path.Combine(pending,"python.exe"),Q(Path.Combine(root,"bootstrap_runtime.py"))) {WorkingDirectory=root,UseShellExecute=false};
            psi.EnvironmentVariables.Remove("PYTHONHOME");psi.EnvironmentVariables.Remove("PYTHONPATH");
            psi.EnvironmentVariables["PYTHONUTF8"]="1";
            using(var proc=Process.Start(psi)) {proc.WaitForExit();if(proc.ExitCode!=0)throw new IOException("Dependency setup failed; see Arus Suite Data/logs/online-setup.log.");}
            Directory.Move(pending,runtime);ownPending=false;ownTools=false;
            Console.WriteLine("Installation complete.");return 0;
        } catch(Exception ex) {
            Console.Error.WriteLine(ex.Message);
            try {if(ownPending) Directory.Delete(pending,true);}catch {}
            try {if(ownTools) Directory.Delete(tools,true);}catch {}
            return 1;
        }
    }
}
