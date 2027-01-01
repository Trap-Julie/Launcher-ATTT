using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

static class Entry {
    [STAThread]
    static void Main() {
        try {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),
                                         @"AppData\Local\Programs\Python\Python312\pythonw.exe");
            if (!File.Exists(python)) throw new FileNotFoundException("Python 3.12 introuvable", python);
            string mode = Application.ExecutablePath.EndsWith("Planner.exe") ? "planner" : "loader";
            Process.Start(new ProcessStartInfo(python, "-I -B \"" + Path.Combine(root,"desktop.pyw") + "\" " + mode)
                          { WorkingDirectory=root, UseShellExecute=false });
        } catch (Exception ex) { MessageBox.Show(ex.Message, "ATTT"); }
    }
}
