using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Windows.Forms;
[assembly:System.Reflection.AssemblyTitle("Arus Suite")]
[assembly:System.Reflection.AssemblyProduct("Arus Suite")]
[assembly:System.Reflection.AssemblyCompany("Arus Suite")]
[assembly:System.Reflection.AssemblyVersion("2.50.0.0")]
[assembly:System.Reflection.AssemblyFileVersion("2.50.0.0")]
internal static class Launcher {
    // Windows command-line encoding, including quoted backslashes and embedded quotes.
    static string Quote(string s) {
        var b=new StringBuilder("\""); int slashes=0;
        foreach(char c in s) {
            if(c=='\\') {slashes++; continue;}
            if(c=='"') {b.Append('\\',slashes*2+1);b.Append('"');}
            else {b.Append('\\',slashes);b.Append(c);}
            slashes=0;
        }
        b.Append('\\',slashes*2);b.Append('"');return b.ToString();
    }
    [STAThread]
    public static int Main(string[] args) {
        try {
            string root=AppDomain.CurrentDomain.BaseDirectory;
            string python=Path.Combine(root,"runtime","python.exe");
            if(!File.Exists(python))throw new FileNotFoundException("Arus runtime is missing. Reinstall the application.");
            bool wait=args.Contains("--wait");
            string command="-m arus.desktop "+String.Join(" ",args.Where(a=>a!="--wait").Select(Quote));
            if(!args.Any(a=>a=="--data"||a.StartsWith("--data="))) {
                string local=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                string legacy=Path.Combine(local,"Arus Suite 1.2 Preview Data","projects");
                string standard=Path.Combine(local,"Arus Suite Data","projects");
                command+=" --data "+Quote(Directory.Exists(legacy)?legacy:standard);
            }
            var start=new ProcessStartInfo(python,command) {WorkingDirectory=root,UseShellExecute=false,CreateNoWindow=true,WindowStyle=ProcessWindowStyle.Hidden};
            using(var process=Process.Start(start)) {
                if(wait) {process.WaitForExit();return process.ExitCode;}
            }
            return 0;
        } catch(Exception ex) {
            if(!args.Contains("--no-browser"))MessageBox.Show(ex.Message,"Arus Suite",MessageBoxButtons.OK,MessageBoxIcon.Error);
            return 1;
        }
    }
}
