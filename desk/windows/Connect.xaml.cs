using System;
using System.Windows;
using System.Windows.Threading;

public partial class Connect : Window
{
    public Connect(string[] fields, Action<string> send)
    {
        InitializeComponent();
        Device.Text = fields[4]+"   ·   "+fields[3];
        Code.Text = fields[2].Insert(4," ");
        var expires = DateTime.UtcNow.AddSeconds(60);
        var timer = new DispatcherTimer { Interval=TimeSpan.FromSeconds(1) };
        bool approved=false;
        timer.Tick += (_,__) => {
            int left=(int)Math.Ceiling((expires-DateTime.UtcNow).TotalSeconds);
            if (left<=0) Close();
            else Deny.Content=$"拒绝 ({left})";
        };
        Allow.Click += (_,__) => { approved=true; Close(); };
        Deny.Click += (_,__) => Close();
        Closed += (_,__) => {
            timer.Stop();
            send((approved ? "allow " : "deny ")+fields[1]);
        };
        timer.Start();
    }
}
