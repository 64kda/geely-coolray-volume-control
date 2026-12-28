"""Host-side execution of the actual AccessoryService against small Android doubles.
Not an Android SDK compilation, emulator, HID transport or firmware test.
Run with Python 3 and JDK 11+ (java with jdk.compiler).
"""
import pathlib
import subprocess
import tempfile
import textwrap

ROOT = pathlib.Path(__file__).resolve().parents[1]
SERVICE = ROOT / "app/src/main/java/rubberbigpepper/VolumeControl/redesign/AccessoryService.java"
STUBS = {
"android/content/SharedPreferences.java": """
package android.content;
import java.util.*;
public class SharedPreferences {
  private final Map<String,Object> values=new HashMap<>();
  private final List<OnSharedPreferenceChangeListener> listeners=new ArrayList<>();
  public interface OnSharedPreferenceChangeListener {void onSharedPreferenceChanged(SharedPreferences p,String k);}
  public String getString(String k,String d){return (String)values.getOrDefault(k,d);}
  public int getInt(String k,int d){return (Integer)values.getOrDefault(k,d);}
  public boolean getBoolean(String k,boolean d){return (Boolean)values.getOrDefault(k,d);}
  public void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l){listeners.add(l);}
  public void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l){listeners.remove(l);}
  public Editor edit(){return new Editor();}
  public class Editor {
    Map<String,Object> edits=new LinkedHashMap<>();
    public Editor putString(String k,String v){edits.put(k,v);return this;}
    public Editor putInt(String k,int v){edits.put(k,v);return this;}
    public Editor putBoolean(String k,boolean v){edits.put(k,v);return this;}
    public Editor remove(String k){edits.put(k,null);return this;}
    public void apply(){
      List<String> changed=new ArrayList<>();
      for(String k:edits.keySet()){
        Object old=values.get(k),v=edits.get(k);
        if(!Objects.equals(old,v)){changed.add(k);if(v==null)values.remove(k);else values.put(k,v);}
      }
      for(String k:changed)for(OnSharedPreferenceChangeListener l:new ArrayList<>(listeners))l.onSharedPreferenceChanged(SharedPreferences.this,k);
    }
  }
}
""",
"android/content/Context.java": """
package android.content;
import android.media.AudioManager;
public class Context {
  public static final int MODE_PRIVATE=0;
  public static final String AUDIO_SERVICE="audio";
  public static SharedPreferences prefs=new SharedPreferences();
  public static AudioManager audio=new AudioManager();
  public static BroadcastReceiver receiver;
  public SharedPreferences getSharedPreferences(String n,int m){return prefs;}
  public Object getSystemService(String n){return audio;}
  public Intent registerReceiver(BroadcastReceiver r,IntentFilter f){receiver=r;return null;}
  public void unregisterReceiver(BroadcastReceiver r){if(receiver!=r)throw new IllegalArgumentException();receiver=null;}
  public void startActivity(Intent i){}
}
""",
"android/content/Intent.java": """
package android.content;
import java.util.*;
public class Intent {
 public static final String ACTION_SCREEN_ON="screen_on";
 private final String action;private final Map<String,Object> extras=new HashMap<>();
 public Intent(String a){action=a;} public String getAction(){return action;}
 public Intent putExtra(String k,Object v){extras.put(k,v);return this;}
 public int getIntExtra(String k,int d){return (Integer)extras.getOrDefault(k,d);}
 @SuppressWarnings("unchecked") public <T> T getParcelableExtra(String k){return (T)extras.get(k);}
}
""",
"android/content/IntentFilter.java": "package android.content; public class IntentFilter {public IntentFilter(String a){} public void addAction(String a){}}",
"android/content/BroadcastReceiver.java": "package android.content; public abstract class BroadcastReceiver {public abstract void onReceive(Context c,Intent i);}",
"android/content/DialogInterface.java": "package android.content; public interface DialogInterface {interface OnClickListener{void onClick(DialogInterface d,int n);}}",
"android/accessibilityservice/AccessibilityService.java": """
package android.accessibilityservice;
import android.content.*; import android.view.*; import android.view.accessibility.*;
public abstract class AccessibilityService extends Context {
 protected void onServiceConnected(){} protected boolean onKeyEvent(KeyEvent e){return false;}
 public abstract void onAccessibilityEvent(AccessibilityEvent e);public abstract void onInterrupt();
 public boolean onUnbind(Intent i){return false;}public void onDestroy(){}
}
""",
"android/view/accessibility/AccessibilityEvent.java": "package android.view.accessibility; public class AccessibilityEvent {}",
"android/view/InputDevice.java": """
package android.view; import java.util.*;
public class InputDevice {
 public static Map<Integer,InputDevice> devices=new LinkedHashMap<>();
 final String descriptor;final boolean virtual;public InputDevice(String d,boolean v){descriptor=d;virtual=v;}
 public String getDescriptor(){return descriptor;} public boolean isVirtual(){return virtual;}public String getName(){return descriptor;}
 public static InputDevice getDevice(int id){return devices.get(id);}
 public static int[] getDeviceIds(){return devices.keySet().stream().mapToInt(Integer::intValue).toArray();}
}
""",
"android/view/KeyEvent.java": """
package android.view;
public class KeyEvent {
 public static final int ACTION_DOWN=0,ACTION_UP=1,ACTION_MULTIPLE=2,KEYCODE_VOLUME_UP=24,KEYCODE_VOLUME_DOWN=25,KEYCODE_VOLUME_MUTE=164,
 KEYCODE_MEDIA_PLAY_PAUSE=85,KEYCODE_MEDIA_NEXT=87,KEYCODE_MEDIA_PREVIOUS=88,KEYCODE_UNKNOWN=0,KEYCODE_POWER=26,KEYCODE_HOME=3,KEYCODE_BACK=4;
 final int id,code,action,repeat;final long time;
 public KeyEvent(int i,int k,int a,int r,long t){id=i;code=k;action=a;repeat=r;time=t;}
 public InputDevice getDevice(){return InputDevice.getDevice(id);} public int getDeviceId(){return id;}
 public int getKeyCode(){return code;} public int getAction(){return action;}public int getRepeatCount(){return repeat;}public long getDownTime(){return time;}
}
""",
"android/view/View.java": "package android.view; public class View {public interface OnClickListener{void onClick(View v);} public void setOnClickListener(OnClickListener l){}}",
"android/media/AudioManager.java": """
package android.media;
public class AudioManager {
 public static final int STREAM_MUSIC=3,ADJUST_RAISE=1,ADJUST_LOWER=-1;
 public int level=5,max=10,calls=0;public boolean fail;
 public void adjustStreamVolume(int s,int d,int f){if(fail)throw new IllegalStateException();calls++;level=Math.max(0,Math.min(max,level+d));}
 public void setStreamVolume(int s,int v,int f){if(fail)throw new IllegalStateException();calls++;level=Math.max(0,Math.min(max,v));}
 public int getStreamVolume(int s){return level;}public int getStreamMaxVolume(int s){return max;}
}
""",
"android/os/Build.java": "package android.os; public class Build {public static class VERSION {public static int SDK_INT=18;}}",
"android/os/SystemClock.java": "package android.os; public class SystemClock {public static long uptimeMillis(){return Handler.now;}}",
"android/os/Handler.java": """
package android.os; import java.util.*;
public class Handler {
 public static long now=0;
 static class Event {long at;Runnable r;Event(long a,Runnable b){at=a;r=b;}}
 static List<Event> queue=new ArrayList<>();
 public boolean post(Runnable r){return postDelayed(r,0);}
 public boolean postDelayed(Runnable r,long d){queue.add(new Event(now+d,r));return true;}
 public void removeCallbacks(Runnable r){queue.removeIf(e->e.r==r);}
 public static void reset(){queue.clear();now=0;}public static int pending(){return queue.size();}
 public static void advance(long delta){long end=now+delta;int guard=1000;
   while(true){Event next=queue.stream().min(Comparator.comparingLong(e->e.at)).orElse(null);
    if(next==null||next.at>end)break;if(--guard<=0)throw new AssertionError("unbounded retries");
    queue.remove(next);now=next.at;next.r.run();
   }now=end;
 }
}
""",
"android/bluetooth/BluetoothDevice.java": """
package android.bluetooth; public class BluetoothDevice {
 public static final String EXTRA_DEVICE="device";final String address;
 public BluetoothDevice(String a){address=a;}public String getAddress(){return address;}public String getName(){return address;}
}
""",
"android/bluetooth/BluetoothProfile.java": """
package android.bluetooth;public interface BluetoothProfile {
 int STATE_DISCONNECTED=0,STATE_CONNECTING=1,STATE_CONNECTED=2;String EXTRA_STATE="profile_state";
 int getConnectionState(BluetoothDevice d);
 interface ServiceListener {void onServiceConnected(int p,BluetoothProfile proxy);void onServiceDisconnected(int p);}
}
""",
"android/bluetooth/BluetoothAdapter.java": """
package android.bluetooth;import android.content.*;import java.util.*;
public class BluetoothAdapter {
 public static final String ACTION_STATE_CHANGED="bt_state",EXTRA_STATE="bt_extra_state";public static final int STATE_ON=12;
 public static BluetoothAdapter instance=new BluetoothAdapter();
 public boolean enabled=true,available=true,synchronous=false;public int requests,closes;
 public Set<BluetoothDevice> bonded=new LinkedHashSet<>();
 public List<BluetoothProfile.ServiceListener> listeners=new ArrayList<>();
 public Proxy proxy=new Proxy();
 public static BluetoothAdapter getDefaultAdapter(){return instance;}
 public boolean isEnabled(){return enabled;}public Set<BluetoothDevice> getBondedDevices(){return bonded;}
 public boolean getProfileProxy(Context c,BluetoothProfile.ServiceListener l,int p){
  requests++; if(!available)return false;listeners.add(l);if(synchronous)l.onServiceConnected(p,proxy);return true;}
 public void deliver(){listeners.get(listeners.size()-1).onServiceConnected(4,proxy);}
 public void closeProfileProxy(int p,BluetoothProfile x){closes++;}
 public static class Proxy implements BluetoothProfile {
  public int state=STATE_DISCONNECTED,calls;public boolean fail,accepted=true;
  public BluetoothDevice last;
  public int getConnectionState(BluetoothDevice d){return state;}
  public boolean connect(BluetoothDevice d){calls++;last=d;if(fail)throw new IllegalStateException();return accepted;}
 }
}
""",
"android/app/Activity.java": "package android.app; public class Activity extends android.content.Context {}",
"android/app/AlertDialog.java": """
package android.app; import android.content.*;
public class AlertDialog {
 public static DialogInterface.OnClickListener choice;public static String title;
 public static class Builder {
  public Builder(Context c){}public Builder setTitle(String s){title=s;return this;}
  public Builder setItems(String[] s,DialogInterface.OnClickListener l){choice=l;return this;}
  public Builder setNegativeButton(String s,DialogInterface.OnClickListener l){return this;}
  public AlertDialog show(){return new AlertDialog();}
 }
}
""",
"android/widget/Button.java":"package android.widget; import android.view.View;import android.content.Context;public class Button extends View {public Button(Context c){}public void setText(String s){}}",
"android/widget/LinearLayout.java":"package android.widget; import android.view.View;public class LinearLayout {public void addView(View v,LayoutParams p){}public static class LayoutParams{public LayoutParams(int a,int b){}}}",
"android/widget/Toast.java":"package android.widget; import android.content.Context;public class Toast {public static final int LENGTH_LONG=1;public static Toast makeText(Context c,String s,int l){return new Toast();}public void show(){}}",
"android/provider/Settings.java":"package android.provider;public class Settings {public static final String ACTION_ACCESSIBILITY_SETTINGS=\"accessibility\",ACTION_BLUETOOTH_SETTINGS=\"bluetooth\";}",
}
HARNESS = r"""
package rubberbigpepper.VolumeControl.redesign;
import android.app.*;import android.bluetooth.*;import android.content.*;import android.os.*;import android.view.*;
import java.lang.reflect.*;import java.util.*;
public class HidHostTest {
 static AccessoryService s;static BluetoothAdapter a;static BluetoothDevice target;
 static int passed=0,failed=0;
 static final int U=24,D=25,M=164;
 static void expect(boolean b,String m){if(!b)throw new AssertionError(m);}
 static void setup(boolean auto){
   Handler.reset();Context.prefs=new SharedPreferences();Context.audio=new android.media.AudioManager();Context.receiver=null;
   Build.VERSION.SDK_INT=18;BluetoothAdapter.instance=new BluetoothAdapter();a=BluetoothAdapter.instance;
   target=new BluetoothDevice("AA");a.bonded.add(target);a.bonded.add(new BluetoothDevice("BB"));
   InputDevice.devices.clear();InputDevice.devices.put(1,new InputDevice("knob",false));InputDevice.devices.put(2,new InputDevice("wheel",false));InputDevice.devices.put(3,new InputDevice("knob",true));
   Context.prefs.edit().putString("descriptor","knob").putString("bluetoothAddress","AA").putBoolean("autoReconnect",auto).apply();
   s=new AccessoryService();
 }
 static void start(){s.onServiceConnected();}
 static boolean key(int id,int k,int action,int repeat,long t){return s.onKeyEvent(new KeyEvent(id,k,action,repeat,t));}
 static void pulse(int id,int k,long t){expect(key(id,k,0,0,t),"DOWN not consumed");expect(key(id,k,1,0,t),"UP not consumed");}
 static void broadcast(Intent i){Context.receiver.onReceive(s,i);}
 static void hid(BluetoothDevice d,int state){broadcast(new Intent("android.bluetooth.input.profile.action.CONNECTION_STATE_CHANGED").putExtra(BluetoothDevice.EXTRA_DEVICE,d).putExtra(BluetoothProfile.EXTRA_STATE,state));}
 static void openMenu()throws Exception {Method m=AccessoryService.class.getDeclaredMethod("show",Activity.class,SharedPreferences.class);m.setAccessible(true);m.invoke(null,new Activity(),Context.prefs);}
 static String status()throws Exception {Field r=AccessoryService.class.getDeclaredField("reconnect");r.setAccessible(true);Object v=r.get(s);Field f=v.getClass().getDeclaredField("status");f.setAccessible(true);return (String)f.get(v);}
 interface Check {void run()throws Exception;}
 static void test(String name,Check c){
  try{c.run();System.out.println("PASS "+name);passed++;}
  catch(Throwable e){System.out.println("FAIL "+name+": "+e);failed++;}
  finally{if(s!=null)s.onDestroy();}
 }
 public static void main(String[] args)throws Exception {
   test("unselected passes through",()->{setup(false);Context.prefs.edit().remove("descriptor").apply();start();expect(!key(1,U,0,0,1)&&Context.audio.calls==0,"unselected stole key");});
   test("selected rotation and matching UP",()->{setup(false);start();pulse(1,U,1);pulse(1,D,2);expect(Context.audio.level==5&&Context.audio.calls==2,"volume mismatch");});
   test("unrelated and virtual keys untouched",()->{setup(false);start();expect(!key(2,U,0,0,1)&&!key(2,U,1,0,1)&&!key(3,U,0,0,2)&&!key(99,U,0,0,3)&&Context.audio.calls==0,"foreign key");});
   test("media and reserved keys pass through",()->{setup(false);start();for(int k:new int[]{85,87,88,26,3,4,0})expect(!key(1,k,0,0,k),"stolen "+k);});
   test("held rotation repeats, orphan repeat passes",()->{setup(false);start();expect(key(1,U,0,0,1)&&key(1,U,0,1,1)&&key(1,U,1,0,1),"pair");expect(!key(1,U,0,2,2)&&Context.audio.level==7,"wrong repeat");});
   test("duplicate initial DOWN does not double step",()->{setup(false);start();expect(key(1,U,0,0,1)&&key(1,U,0,0,1)&&key(1,U,1,0,1),"pair");expect(Context.audio.calls==1,"duplicate step");});
   test("volume bounds",()->{setup(false);start();for(int i=0;i<20;i++)pulse(1,U,i);expect(Context.audio.level==10,"upper");for(int i=0;i<20;i++)pulse(1,D,100+i);expect(Context.audio.level==0,"lower");});
   test("mute and restore, repeat ignored",()->{setup(false);start();expect(key(1,M,0,0,1)&&key(1,M,0,1,1)&&key(1,M,1,0,1),"mute pair");expect(Context.audio.level==0&&Context.audio.calls==1,"mute repeat");pulse(1,M,2);expect(Context.audio.level==5,"restore");});
   test("audio error passes original key",()->{setup(false);start();Context.audio.fail=true;expect(!key(1,U,0,0,1)&&!key(1,U,1,0,1),"lost key");});
   test("learning no volume change, unique mapping",()->{setup(false);start();openMenu();AlertDialog.choice.onClick(null,5);pulse(1,D,1);expect(Context.audio.calls==0&&Context.prefs.getInt("up",0)==D&&Context.prefs.getInt("down",0)==-1,"learn");pulse(1,D,2);expect(Context.audio.level==6,"learned step");});
   test("learning timeout and other device",()->{setup(false);start();openMenu();AlertDialog.choice.onClick(null,5);expect(!key(2,30,0,0,1),"foreign learned");Handler.advance(15001);expect(!key(1,30,0,0,2)&&Context.prefs.getInt("up",U)==U,"late event learned");});
   test("switching input resets old custom mappings",()->{setup(false);start();Context.prefs.edit().putInt("up",30).apply();openMenu();AlertDialog.choice.onClick(null,0);AlertDialog.choice.onClick(null,1);expect(Context.prefs.getString("descriptor","").equals("wheel"),"wrong input");expect(Context.prefs.getInt("up",U)==U,"stale mapping");});
   test("reset cancels pending learning",()->{setup(false);start();openMenu();AlertDialog.choice.onClick(null,5);openMenu();AlertDialog.choice.onClick(null,8);expect(!key(1,30,0,0,1),"learning still armed");});
   test("default/off does not request BT",()->{setup(false);start();broadcast(new Intent(Intent.ACTION_SCREEN_ON));expect(a.requests==0&&Context.audio.calls==0,"unexpected startup action");});
   test("Bluetooth off waits for ON",()->{setup(true);a.enabled=false;start();expect(a.requests==0,"requested while off");a.enabled=true;broadcast(new Intent(BluetoothAdapter.ACTION_STATE_CHANGED).putExtra(BluetoothAdapter.EXTRA_STATE,12));expect(a.requests==1,"did not request");});
   test("only chosen bonded target, no boot audio changes",()->{setup(true);start();a.deliver();Handler.advance(0);expect(a.proxy.calls==1&&a.proxy.last==target&&Context.audio.calls==0,"wrong target/audio");});
   test("bounded reconnect when device absent",()->{setup(true);start();a.deliver();Handler.advance(60000);expect(a.proxy.calls==4&&Handler.pending()==0,"retry count "+a.proxy.calls);});
   test("synchronous profile callback has one retry schedule",()->{setup(true);a.synchronous=true;start();Handler.advance(0);expect(Handler.pending()==1,"duplicate timers "+Handler.pending());Handler.advance(60000);expect(a.proxy.calls==4&&Handler.pending()==0,"retry count");});
   test("connected proxy stops retries and disconnect re-arms",()->{setup(true);start();a.proxy.state=2;a.deliver();Handler.advance(0);expect(a.closes==1&&a.proxy.calls==0&&Handler.pending()==0,"connected retry");hid(target,0);expect(a.requests==2,"no rearm");});
   test("disabled mode ignores connection broadcasts",()->{setup(false);start();hid(target,2);expect(status().contains("выключено"),"wrong status "+status());hid(target,0);expect(a.requests==0,"unexpected reconnect");});
   test("late proxy callback after disable closes without request",()->{setup(true);start();Context.prefs.edit().putBoolean("autoReconnect",false).apply();a.deliver();Handler.advance(60000);expect(a.closes==1&&a.proxy.calls==0&&Handler.pending()==0,"stale callback");});
   test("missing bonded target never queries profile",()->{setup(true);a.bonded.clear();start();expect(a.requests==0,"unbonded target");});
   test("unsupported API skips hidden profile",()->{setup(true);Build.VERSION.SDK_INT=30;start();expect(a.requests==0,"hidden profile on new API");});
   test("unsupported profile and reflection failure terminate",()->{setup(true);a.available=false;start();expect(Handler.pending()==0,"timers");a.available=true;broadcast(new Intent(Intent.ACTION_SCREEN_ON));a.proxy.fail=true;a.deliver();Handler.advance(60000);expect(a.proxy.calls==1&&Handler.pending()==0,"failure loop");});
   test("service teardown stops timers and unregisters receiver",()->{setup(true);start();a.deliver();Handler.advance(0);s.onDestroy();Handler.advance(60000);expect(Context.receiver==null&&a.proxy.calls==1&&Handler.pending()==0,"teardown");});
   test("forget clears mappings and auto mode",()->{setup(true);start();Context.prefs.edit().putInt("up",31).apply();openMenu();AlertDialog.choice.onClick(null,5);openMenu();AlertDialog.choice.onClick(null,9);expect(Context.prefs.getString("descriptor","").isEmpty()&&Context.prefs.getString("bluetoothAddress","").isEmpty()&&!Context.prefs.getBoolean("autoReconnect",true)&&Context.prefs.getInt("up",U)==U,"forget incomplete");expect(!key(1,31,0,0,1)&&Handler.pending()==0,"after forget");});
   test("wake re-arms a finished retry cycle",()->{setup(true);start();a.deliver();Handler.advance(60000);expect(a.proxy.calls==4,"initial cycle");broadcast(new Intent(Intent.ACTION_SCREEN_ON));a.deliver();Handler.advance(60000);expect(a.requests==2&&a.proxy.calls==8&&Handler.pending()==0,"wake cycle");});
   test("missing profile callback times out",()->{setup(true);start();Handler.advance(60000);expect(a.requests==1&&a.proxy.calls==0&&Handler.pending()==0,"timeout");a.deliver();Handler.advance(0);expect(a.closes==1&&a.proxy.calls==0,"late proxy");});
   test("selection change between DOWN and UP preserves ownership",()->{setup(false);start();expect(key(1,U,0,0,1),"down");Context.prefs.edit().putString("descriptor","wheel").apply();expect(key(1,U,1,0,1)&&!key(1,U,0,0,2),"old device");pulse(2,U,3);expect(Context.audio.level==7,"new input");});
   test("service restart preserves selected profile without changing audio",()->{setup(true);start();s.onDestroy();s=new AccessoryService();start();expect(a.requests==2&&Context.audio.calls==0,"restart");pulse(1,U,1);expect(Context.audio.calls==1,"saved device");});
   System.out.println("RESULT "+passed+" passed, "+failed+" failed");
   if(failed>0)System.exit(1);
 }
}
"""
def main():
    with tempfile.TemporaryDirectory() as tmp:
        base=pathlib.Path(tmp)
        for name,code in STUBS.items():
            f=base/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(textwrap.dedent(code))
        test=base/"rubberbigpepper/VolumeControl/redesign/HidHostTest.java"
        test.parent.mkdir(parents=True,exist_ok=True);test.write_text(HARNESS)
        out=base/"out";out.mkdir()
        sources=[str(p) for p in base.rglob("*.java")]+[str(SERVICE)]
        subprocess.run(["java","-m","jdk.compiler/com.sun.tools.javac.Main","-source","8","-target","8","-Xlint:-options","-encoding","UTF-8","-d",str(out),*sources],check=True)
        subprocess.run(["java","-cp",str(out),"rubberbigpepper.VolumeControl.redesign.HidHostTest"],check=True)
if __name__=="__main__":
    main()
