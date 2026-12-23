using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
class Launcher {
    [STAThread] static void Main(){
        string root=AppDomain.CurrentDomain.BaseDirectory;
        try {
            string program=Path.Combine(root,@"runtime\pythonw.exe");
            if(!File.Exists(Path.Combine(root,@"app\studio.py")))throw new Exception("请将 app、runtime 和启动程序放在同一个文件夹。");
            ProcessStartInfo s=new ProcessStartInfo(program,"-X utf8 app\\studio.py");
            s.WorkingDirectory=root;s.UseShellExecute=false;s.CreateNoWindow=true;
            s.EnvironmentVariables.Remove("QT_PLUGIN_PATH");
            s.EnvironmentVariables.Remove("QT_QPA_PLATFORM_PLUGIN_PATH");
            using(Process proc=Process.Start(s)){
                proc.WaitForExit();
                if(proc.ExitCode!=0)MessageBox.Show("程序退出，请查看 "+Path.Combine(root,"运行日志.txt"),"带货精灵");
            }
        }catch(Exception ex){MessageBox.Show(ex.Message,"带货精灵");}
    }
}
