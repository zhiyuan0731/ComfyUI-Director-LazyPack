using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace ComfyDirectorLazySetup
{
    public class InstallerOptions
    {
        public string ComfyDir;
        public bool InstallCore = true;
        public bool InstallNvidiaVfx = true;
        public bool InstallWorkflows = true;
        public bool InstallThirdParty = true;
        public bool IsEnglish = false;
    }

    public static class DeployEngine
    {
        private static readonly string[][] CompanionRepos = new string[][]
        {
            new[] { "ComfyUI_MiniMaxH3_Director", "https://github.com/AIMixer/ComfyUI_MiniMaxH3_Director.git" },
            new[] { "comfyui-kjnodes", "https://github.com/kijai/ComfyUI-KJNodes.git" },
            new[] { "comfyui-easy-use", "https://github.com/yolain/ComfyUI-Easy-Use.git" },
            new[] { "rgthree-comfy", "https://github.com/rgthree/rgthree-comfy.git" }
        };

        public static string NormalizeComfyRoot(string rawPath)
        {
            if (string.IsNullOrWhiteSpace(rawPath)) return null;
            string p = rawPath.Trim().Trim('"');
            if (IsValidComfyRoot(p)) return Path.GetFullPath(p);
            string sub = Path.Combine(p, "ComfyUI");
            if (IsValidComfyRoot(sub)) return Path.GetFullPath(sub);
            string sub2 = Path.Combine(p, "ComfyUI-Installs", "ComfyUI", "ComfyUI");
            if (IsValidComfyRoot(sub2)) return Path.GetFullPath(sub2);
            return null;
        }

        public static bool IsValidComfyRoot(string path)
        {
            return !string.IsNullOrWhiteSpace(path)
                && Directory.Exists(path)
                && File.Exists(Path.Combine(path, "main.py"))
                && Directory.Exists(Path.Combine(path, "custom_nodes"));
        }

        public static string AutoDetectComfyRoot()
        {
            var candidates = new List<string>();
            try
            {
                string appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
                string cfgPath = Path.Combine(appData, "ComfyUI", "config.json");
                if (File.Exists(cfgPath))
                {
                    string json = File.ReadAllText(cfgPath, Encoding.UTF8);
                    var m = Regex.Match(json, "\"basePath\"\\s*:\\s*\"([^\"]+)\"");
                    if (m.Success)
                    {
                        string bp = m.Groups[1].Value.Replace("\\\\", "\\");
                        candidates.Add(bp);
                        candidates.Add(Path.Combine(bp, "ComfyUI"));
                    }
                }
            }
            catch { }

            foreach (var drive in DriveInfo.GetDrives())
            {
                if (!drive.IsReady) continue;
                string r = drive.RootDirectory.FullName;
                candidates.Add(Path.Combine(r, "Comfy-Desktop", "ComfyUI-Installs", "ComfyUI", "ComfyUI"));
                candidates.Add(Path.Combine(r, "ComfyUI_windows_portable", "ComfyUI"));
                candidates.Add(Path.Combine(r, "ComfyUI"));
            }

            foreach (string c in candidates)
            {
                string norm = NormalizeComfyRoot(c);
                if (norm != null) return norm;
            }
            return "";
        }

        public static string FindComfyPython(string comfyDir)
        {
            string parent = Directory.GetParent(comfyDir) != null ? Directory.GetParent(comfyDir).FullName : comfyDir;
            string[] candidates = new[]
            {
                Path.Combine(comfyDir, ".venv", "Scripts", "python.exe"),
                Path.Combine(parent, ".venv", "Scripts", "python.exe"),
                Path.Combine(parent, "python_embeded", "python.exe")
            };
            foreach (string c in candidates)
            {
                if (File.Exists(c)) return c;
            }
            return null;
        }

        private static bool IsCommandAvailable(string exe)
        {
            try
            {
                var psi = new ProcessStartInfo(exe, "--version")
                {
                    CreateNoWindow = true,
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true
                };
                using (var p = Process.Start(psi))
                {
                    p.WaitForExit(4000);
                    return p.ExitCode == 0;
                }
            }
            catch
            {
                return false;
            }
        }

        private static void RunCommand(string fileName, string arguments, Action<string> log)
        {
            var psi = new ProcessStartInfo(fileName, arguments)
            {
                CreateNoWindow = true,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8
            };
            using (var proc = new Process { StartInfo = psi })
            {
                proc.OutputDataReceived += (s, e) => { if (!string.IsNullOrWhiteSpace(e.Data)) log("  " + e.Data); };
                proc.ErrorDataReceived += (s, e) => { if (!string.IsNullOrWhiteSpace(e.Data)) log("  " + e.Data); };
                proc.Start();
                proc.BeginOutputReadLine();
                proc.BeginErrorReadLine();
                proc.WaitForExit();
            }
        }

        public static void RunDeploy(InstallerOptions opts, Action<string> log, Action<int> progress)
        {
            bool en = opts.IsEnglish;
            string comfyRoot = NormalizeComfyRoot(opts.ComfyDir);
            if (comfyRoot == null)
            {
                throw new InvalidOperationException(
                    en
                        ? "Invalid ComfyUI directory (main.py and custom_nodes not found)."
                        : "所选目录不是有效的 ComfyUI 根目录（未找到 main.py 与 custom_nodes）。"
                );
            }

            progress(8);
            log(en ? "Target ComfyUI: " + comfyRoot : "目标 ComfyUI 目录：" + comfyRoot);

            Stream resStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("ComfyLazyPayload.zip");
            if (resStream == null)
            {
                throw new InvalidOperationException("Embedded payload ComfyLazyPayload.zip is missing!");
            }

            int extractedFiles = 0;
            using (resStream)
            using (var archive = new ZipArchive(resStream, ZipArchiveMode.Read))
            {
                int totalEntries = Math.Max(1, archive.Entries.Count);
                int idx = 0;
                foreach (var entry in archive.Entries)
                {
                    idx++;
                    string rel = entry.FullName.Replace('\\', '/').TrimStart('/');
                    if (string.IsNullOrEmpty(rel) || rel.EndsWith("/")) continue;

                    bool shouldExtract = false;
                    string destPath = null;

                    if (rel.StartsWith("custom_nodes/ComfyUI_LiveMonitor_Sidebar/", StringComparison.OrdinalIgnoreCase))
                    {
                        if (opts.InstallCore)
                        {
                            shouldExtract = true;
                            destPath = Path.Combine(comfyRoot, rel.Replace('/', Path.DirectorySeparatorChar));
                        }
                    }
                    else if (rel.StartsWith("custom_nodes/ComfyUI_Nvidia_VFX_Nodes/", StringComparison.OrdinalIgnoreCase))
                    {
                        if (opts.InstallNvidiaVfx)
                        {
                            shouldExtract = true;
                            destPath = Path.Combine(comfyRoot, rel.Replace('/', Path.DirectorySeparatorChar));
                        }
                    }
                    else if (rel.StartsWith("workflows/", StringComparison.OrdinalIgnoreCase))
                    {
                        if (opts.InstallWorkflows)
                        {
                            shouldExtract = true;
                            string wfName = rel.Substring("workflows/".Length);
                            destPath = Path.Combine(comfyRoot, "user", "default", "workflows", wfName.Replace('/', Path.DirectorySeparatorChar));
                        }
                    }

                    if (shouldExtract && destPath != null)
                    {
                        string dir = Path.GetDirectoryName(destPath);
                        if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                        entry.ExtractToFile(destPath, true);
                        extractedFiles++;
                    }
                    progress(10 + (idx * 50) / totalEntries);
                }
            }

            log(
                en
                    ? string.Format("Extracted {0} bundled plugin & workflow files.", extractedFiles)
                    : string.Format("已成功部署 {0} 个内置自研插件与精选工作流文件。", extractedFiles)
            );

            string pyExe = FindComfyPython(comfyRoot);
            if (opts.InstallCore && pyExe != null)
            {
                string reqFile = Path.Combine(comfyRoot, "custom_nodes", "ComfyUI_LiveMonitor_Sidebar", "requirements.txt");
                if (File.Exists(reqFile))
                {
                    log(en ? "Checking Python dependencies (pyyaml)..." : "正在检查 Python 环境依赖 (pyyaml)...");
                    RunCommand(pyExe, string.Format("-m pip install -q -r \"{0}\"", reqFile), log);
                }
            }
            progress(68);

            if (opts.InstallThirdParty)
            {
                log(en ? "Checking companion third-party nodes..." : "正在检查配套第三方节点...");
                if (!IsCommandAvailable("git"))
                {
                    log(
                        en
                            ? "Notice: 'git' is not installed on this PC. Skipped auto-cloning 3rd-party nodes (all core plugins & workflows are ready!)."
                            : "提示：未检测到系统 Git，已跳过在线克隆第三方节点（自研核心插件与工作流已全部安装就绪！）。"
                    );
                }
                else
                {
                    int stepIdx = 0;
                    foreach (var repo in CompanionRepos)
                    {
                        stepIdx++;
                        string folder = repo[0];
                        string url = repo[1];
                        string target = Path.Combine(comfyRoot, "custom_nodes", folder);
                        if (Directory.Exists(target))
                        {
                            log((en ? "Already exists, skipped: " : "已存在，跳过拉取：") + folder);
                        }
                        else
                        {
                            log((en ? "Cloning " : "正在克隆 ") + folder + " ...");
                            RunCommand("git", string.Format("clone --depth 1 \"{0}\" \"{1}\"", url, target), log);
                            string req = Path.Combine(target, "requirements.txt");
                            if (pyExe != null && File.Exists(req))
                            {
                                RunCommand(pyExe, string.Format("-m pip install -q -r \"{0}\"", req), log);
                            }
                        }
                        progress(68 + (stepIdx * 28) / CompanionRepos.Length);
                    }
                }
            }

            progress(100);
            log(
                en
                    ? "✅ All done! Restart ComfyUI to enjoy the toolkit (click [EN / 中文] in panels anytime)."
                    : "✅ 全部部署完成！请重启 ComfyUI 生效（面板内可随时一键切换 中文 / EN）。"
            );
        }
    }

    public class MainForm : Form
    {
        private bool isEn;
        private Label lblTitle;
        private Label lblSubtitle;
        private Button btnLang;
        private Label lblPath;
        private TextBox txtPath;
        private Button btnBrowse;
        private CheckBox chkCore;
        private CheckBox chkNvidia;
        private CheckBox chkWorkflows;
        private CheckBox chkThirdParty;
        private ProgressBar progressBar;
        private TextBox txtLog;
        private Button btnInstall;

        public MainForm()
        {
            isEn = !CultureInfo.CurrentUICulture.TwoLetterISOLanguageName.Equals("zh", StringComparison.OrdinalIgnoreCase);
            BuildUI();
            ApplyLanguage();
            string detected = DeployEngine.AutoDetectComfyRoot();
            if (!string.IsNullOrEmpty(detected))
            {
                txtPath.Text = detected;
                AppendLog(isEn ? "Auto-detected ComfyUI: " + detected : "已自动定位本机 ComfyUI 目录：" + detected);
            }
            else
            {
                AppendLog(
                    isEn
                        ? "Please click [Browse...] to select your ComfyUI folder."
                        : "未在默认位置找到 ComfyUI，请点击右侧「浏览...」选择你的 ComfyUI 目录。"
                );
            }
        }

        private void BuildUI()
        {
            Text = "ComfyUI-Director-LazyPack";
            Size = new Size(680, 540);
            MinimumSize = new Size(650, 520);
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(17, 22, 31);
            ForeColor = Color.FromArgb(241, 245, 249);
            Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Regular);

            lblTitle = new Label
            {
                Location = new Point(22, 18),
                Size = new Size(490, 30),
                Font = new Font("Microsoft YaHei UI", 14f, FontStyle.Bold),
                ForeColor = Color.FromArgb(248, 250, 252)
            };

            btnLang = new Button
            {
                Location = new Point(528, 18),
                Size = new Size(116, 32),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(30, 41, 59),
                ForeColor = Color.FromArgb(147, 197, 253),
                Cursor = Cursors.Hand
            };
            btnLang.FlatAppearance.BorderColor = Color.FromArgb(71, 85, 105);
            btnLang.Click += (s, e) =>
            {
                isEn = !isEn;
                ApplyLanguage();
            };

            lblSubtitle = new Label
            {
                Location = new Point(24, 50),
                Size = new Size(620, 22),
                ForeColor = Color.FromArgb(148, 163, 184)
            };

            lblPath = new Label
            {
                Location = new Point(24, 84),
                Size = new Size(620, 22),
                Font = new Font("Microsoft YaHei UI", 9.5f, FontStyle.Bold),
                ForeColor = Color.FromArgb(186, 230, 253)
            };

            txtPath = new TextBox
            {
                Location = new Point(24, 110),
                Size = new Size(510, 28),
                BackColor = Color.FromArgb(30, 41, 59),
                ForeColor = Color.White,
                BorderStyle = BorderStyle.FixedSingle
            };

            btnBrowse = new Button
            {
                Location = new Point(544, 108),
                Size = new Size(100, 29),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(51, 65, 85),
                ForeColor = Color.White,
                Cursor = Cursors.Hand
            };
            btnBrowse.FlatAppearance.BorderColor = Color.FromArgb(100, 116, 139);
            btnBrowse.Click += OnBrowseClick;

            var grpPanel = new Panel
            {
                Location = new Point(24, 150),
                Size = new Size(620, 128),
                BackColor = Color.FromArgb(24, 33, 47)
            };

            chkCore = MakeCheck(14, 10, true);
            chkNvidia = MakeCheck(14, 38, true);
            chkWorkflows = MakeCheck(14, 66, true);
            chkThirdParty = MakeCheck(14, 94, true);
            grpPanel.Controls.AddRange(new Control[] { chkCore, chkNvidia, chkWorkflows, chkThirdParty });

            progressBar = new ProgressBar
            {
                Location = new Point(24, 290),
                Size = new Size(620, 16),
                Minimum = 0,
                Maximum = 100,
                Value = 0
            };

            txtLog = new TextBox
            {
                Location = new Point(24, 316),
                Size = new Size(620, 118),
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                BackColor = Color.FromArgb(11, 15, 23),
                ForeColor = Color.FromArgb(134, 239, 172),
                BorderStyle = BorderStyle.FixedSingle,
                Font = new Font("Consolas", 9f)
            };

            btnInstall = new Button
            {
                Location = new Point(24, 444),
                Size = new Size(620, 42),
                FlatStyle = FlatStyle.Flat,
                BackColor = Color.FromArgb(22, 163, 74),
                ForeColor = Color.White,
                Font = new Font("Microsoft YaHei UI", 11f, FontStyle.Bold),
                Cursor = Cursors.Hand
            };
            btnInstall.FlatAppearance.BorderColor = Color.FromArgb(74, 222, 128);
            btnInstall.Click += OnInstallClick;

            Controls.AddRange(new Control[]
            {
                lblTitle, btnLang, lblSubtitle, lblPath, txtPath, btnBrowse,
                grpPanel, progressBar, txtLog, btnInstall
            });
        }

        private CheckBox MakeCheck(int x, int y, bool defVal)
        {
            return new CheckBox
            {
                Location = new Point(x, y),
                Size = new Size(592, 24),
                Checked = defVal,
                ForeColor = Color.FromArgb(226, 232, 240),
                Cursor = Cursors.Hand
            };
        }

        private void ApplyLanguage()
        {
            Text = isEn
                ? "ComfyUI-Director-LazyPack · One-Click Installer"
                : "ComfyUI 导演增强套件 · 一键懒人安装器";
            lblTitle.Text = isEn
                ? "✦ ComfyUI Director Lazy Installer"
                : "✦ ComfyUI 导演套件 · 一键懒人包";
            btnLang.Text = isEn ? "🌐 切换中文" : "🌐 English";
            lblSubtitle.Text = isEn
                ? "Standalone GUI setup for ComfyUI Desktop & Portable (supports instant CN/EN toggle)"
                : "免依赖单文件安装：自动适配 ComfyUI 桌面版与便携整合包（插件内同步支持中英切换）";
            lblPath.Text = isEn
                ? "ComfyUI Root Directory (containing main.py & custom_nodes):"
                : "ComfyUI 根目录路径（包含 main.py 与 custom_nodes）：";
            btnBrowse.Text = isEn ? "Browse..." : "浏览...";

            chkCore.Text = isEn
                ? "Core Plugin: Live Monitor + Smart Multi-Media Cards + Left Sidebar Agent Skills"
                : "核心自研插件：实时监控悬浮窗 + 二合一多图/视频/音频卡 + 左侧 Skills 技能库";
            chkNvidia.Text = isEn
                ? "NVIDIA RTX VFX Plugin: RTX 4K Video Super-Resolution & Frame Generation"
                : "RTX 4K 视频超分插件：ComfyUI_Nvidia_VFX_Nodes（超清放大与补帧）";
            chkWorkflows.Text = isEn
                ? "Import 8 Verified Master Workflows (Image Edit / Face Swap / Multi-Ref Video / 4K)"
                : "一键导入 8 套精选调优工作流（改衣换脸 / 多图锁脸原声生视频 / RTX 4K超分等）";
            chkThirdParty.Text = isEn
                ? "Auto-clone missing companion 3rd-party nodes via Git (MiniMaxH3 / KJNodes / EasyUse / rgthree)"
                : "自动检测并按需拉取配套第三方开源节点（MiniMaxH3 / KJNodes / EasyUse / rgthree）";
            btnInstall.Text = isEn ? "🚀 One-Click Install Now" : "🚀 一键安装部署";
        }

        private void OnBrowseClick(object sender, EventArgs e)
        {
            using (var dlg = new FolderBrowserDialog())
            {
                dlg.Description = isEn
                    ? "Select your ComfyUI folder (or ComfyUI_windows_portable folder)"
                    : "请选择你的 ComfyUI 根目录（或 ComfyUI_windows_portable 根目录）";
                if (Directory.Exists(txtPath.Text)) dlg.SelectedPath = txtPath.Text;
                if (dlg.ShowDialog(this) == DialogResult.OK)
                {
                    string norm = DeployEngine.NormalizeComfyRoot(dlg.SelectedPath);
                    txtPath.Text = norm ?? dlg.SelectedPath;
                }
            }
        }

        private void AppendLog(string line)
        {
            if (InvokeRequired)
            {
                BeginInvoke(new Action<string>(AppendLog), line);
                return;
            }
            txtLog.AppendText(line + Environment.NewLine);
        }

        private void SetProgress(int val)
        {
            if (InvokeRequired)
            {
                BeginInvoke(new Action<int>(SetProgress), val);
                return;
            }
            progressBar.Value = Math.Max(0, Math.Min(100, val));
        }

        private async void OnInstallClick(object sender, EventArgs e)
        {
            string norm = DeployEngine.NormalizeComfyRoot(txtPath.Text);
            if (norm == null)
            {
                MessageBox.Show(
                    this,
                    isEn
                        ? "Could not find main.py and custom_nodes in the selected folder.\nPlease choose your ComfyUI root directory."
                        : "所选文件夹下未找到 main.py 和 custom_nodes。\n请选择正确的 ComfyUI 根目录（或便携包目录）。",
                    isEn ? "Invalid Directory" : "目录无效",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Warning
                );
                return;
            }

            txtPath.Text = norm;
            btnInstall.Enabled = false;
            btnBrowse.Enabled = false;
            txtLog.Clear();
            SetProgress(2);

            var opts = new InstallerOptions
            {
                ComfyDir = norm,
                InstallCore = chkCore.Checked,
                InstallNvidiaVfx = chkNvidia.Checked,
                InstallWorkflows = chkWorkflows.Checked,
                InstallThirdParty = chkThirdParty.Checked,
                IsEnglish = isEn
            };

            try
            {
                await Task.Run(() => DeployEngine.RunDeploy(opts, AppendLog, SetProgress));
                MessageBox.Show(
                    this,
                    isEn
                        ? "Deployment succeeded! Restart ComfyUI to load the plugins and workflows."
                        : "一键部署成功！请重启 ComfyUI 即可使用全部插件与工作流。",
                    isEn ? "Completed" : "安装完成",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
            }
            catch (Exception ex)
            {
                AppendLog((isEn ? "ERROR: " : "错误：") + ex.Message);
                MessageBox.Show(this, ex.Message, isEn ? "Error" : "部署出错", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                btnInstall.Enabled = true;
                btnBrowse.Enabled = true;
            }
        }
    }

    public static class Program
    {
        [STAThread]
        public static int Main(string[] args)
        {
            if (args != null && args.Length >= 2 && args[0] == "--self-test")
            {
                try
                {
                    string testDir = args[1];
                    var opts = new InstallerOptions
                    {
                        ComfyDir = testDir,
                        InstallCore = true,
                        InstallNvidiaVfx = true,
                        InstallWorkflows = true,
                        InstallThirdParty = false,
                        IsEnglish = true
                    };
                    DeployEngine.RunDeploy(opts, Console.WriteLine, p => { });
                    Console.WriteLine("[SELF-TEST PASS]");
                    return 0;
                }
                catch (Exception ex)
                {
                    Console.Error.WriteLine("[SELF-TEST FAIL] " + ex);
                    return 1;
                }
            }

            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm());
            return 0;
        }
    }
}
