using System;
using System.Diagnostics;
using System.IO;

class Launcher {
    static int Main(string[] args) {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        bool test = args.Length == 1 && args[0] == "--test";
        bool classic = Path.GetFileName(Environment.GetCommandLineArgs()[0]).Equals("Trx-classic.exe", StringComparison.OrdinalIgnoreCase);
        var info = new ProcessStartInfo(Path.Combine(root, @"runtime\python.exe"),
            "-I -B -X utf8 " + (test ? "tests.py" : classic ? "classic.py" : "app.py"));
        info.WorkingDirectory = root;
        info.UseShellExecute = false;
        info.EnvironmentVariables["TCL_LIBRARY"] = Path.Combine(root, @"runtime\tcl\tcl8.6");
        info.EnvironmentVariables["TK_LIBRARY"] = Path.Combine(root, @"runtime\tcl\tk8.6");
        using (var process = Process.Start(info)) {
            process.WaitForExit();
            if (!test && process.ExitCode != 0) {
                Console.WriteLine("Press Enter to close.");
                Console.ReadLine();
            }
            return process.ExitCode;
        }
    }
}
