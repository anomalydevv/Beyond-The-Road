using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Windows.Forms;

class DustboundLauncher
{
    [STAThread]
    static int Main(string[] args)
    {
        bool test = args.Length == 1 && args[0] == "--test";
        try
        {
            string home = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            if (test) home = Environment.GetEnvironmentVariable("LOCALAPPDATA");
            string root = Path.Combine(home, "Dustbound", "portable");
            Directory.CreateDirectory(root);
            string folder;
            using (Stream data = Assembly.GetExecutingAssembly().GetManifestResourceStream("Dustbound.zip"))
            using (SHA256 sha = SHA256.Create())
            {
                string id = BitConverter.ToString(sha.ComputeHash(data)).Replace("-", "").Substring(0, 24);
                folder = Path.Combine(root, id);
                if (!Directory.Exists(folder))
                {
                    string temp = Path.Combine(root, Guid.NewGuid().ToString("N"));
                    Directory.CreateDirectory(temp);
                    try
                    {
                        data.Position = 0;
                        using (var archive = new ZipArchive(data, ZipArchiveMode.Read))
                            archive.ExtractToDirectory(temp);
                        try { Directory.Move(Path.Combine(temp, "Dustbound"), folder); }
                        catch (IOException) { if (!Directory.Exists(folder)) throw; }
                    }
                    finally { Directory.Delete(temp, true); }
                }
            }
            string mode = test ? "-m tools.acceptance" :
                (args.Length == 1 && args[0] == "--offline" ? "main.py --offline" : "main.py");
            var start = new ProcessStartInfo(Path.Combine(folder, "runtime", "python.exe"), "-X utf8 -B " + mode);
            start.WorkingDirectory = folder;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            using (Process game = Process.Start(start))
            {
                game.WaitForExit();
                if (game.ExitCode != 0) throw new Exception("Oyun hata kodu " + game.ExitCode);
            }
            return 0;
        }
        catch (Exception error)
        {
            if (!test) MessageBox.Show("Dustbound açılamadı. Boş alanı ve klasör izinlerini kontrol et.\n" +
                error.Message, "Dustbound", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
