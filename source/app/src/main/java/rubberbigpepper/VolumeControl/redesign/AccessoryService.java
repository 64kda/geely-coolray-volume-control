package rubberbigpepper.VolumeControl.redesign;

import android.accessibilityservice.AccessibilityService;
import android.bluetooth.*;
import android.content.*;
import android.media.AudioManager;
import android.os.*;
import android.view.*;
import android.view.accessibility.AccessibilityEvent;
import android.widget.*;
import android.app.*;
import android.provider.Settings;
import java.util.*;

/** Opt-in HID key filter. The platform owns USB and Bluetooth HID transport. */
public final class AccessoryService extends AccessibilityService {
    private static final String PREF="HidAccessories", DEVICE="descriptor", BT="bluetoothAddress", AUTO="autoReconnect";
    private static final String[] KEYS={"up","down","mute","play","next","previous"};
    private static final String[] LABELS={"Громче","Тише","Без звука","Пауза / воспроизведение","Следующий трек","Предыдущий трек"};
    private static final int[] DEFAULTS={KeyEvent.KEYCODE_VOLUME_UP,KeyEvent.KEYCODE_VOLUME_DOWN,
        KeyEvent.KEYCODE_VOLUME_MUTE,KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE,KeyEvent.KEYCODE_MEDIA_NEXT,KeyEvent.KEYCODE_MEDIA_PREVIOUS};
    private static AccessoryService active;
    private SharedPreferences prefs;
    private AudioManager audio;
    private final HashMap<String,Integer> consumed=new HashMap<String,Integer>();
    private final Handler handler=new Handler();
    private int learn=-1;
    private long learnUntil;
    private int lastMedia=1;
    private int lastKey=-1;
    private final HidReconnect reconnect=new HidReconnect();
    private static SharedPreferences settings(Context c){return c.getSharedPreferences(PREF,MODE_PRIVATE);}
    private static String descriptor(KeyEvent e){
        InputDevice d=e.getDevice();
        return d==null||d.isVirtual()?null:d.getDescriptor();
    }
    private final SharedPreferences.OnSharedPreferenceChangeListener changes=new SharedPreferences.OnSharedPreferenceChangeListener(){
        public void onSharedPreferenceChanged(SharedPreferences p,String key){
            if(BT.equals(key)||AUTO.equals(key))reconnect.start();
            if(DEVICE.equals(key)){learn=-1;lastKey=-1;lastMedia=1;}
        }
    };
    private final BroadcastReceiver receiver=new BroadcastReceiver(){
        public void onReceive(Context c,Intent i){
            String a=i.getAction();
            if(Intent.ACTION_SCREEN_ON.equals(a))reconnect.start();
            else if(BluetoothAdapter.ACTION_STATE_CHANGED.equals(a)){
                if(i.getIntExtra(BluetoothAdapter.EXTRA_STATE,-1)==BluetoothAdapter.STATE_ON)reconnect.start();
                else reconnect.stop("Bluetooth выключен");
            }else if("android.bluetooth.input.profile.action.CONNECTION_STATE_CHANGED".equals(a)){
                if(!prefs.getBoolean(AUTO,false))return;
                BluetoothDevice d=i.getParcelableExtra(BluetoothDevice.EXTRA_DEVICE);
                if(d!=null&&d.getAddress().equals(prefs.getString(BT,""))){
                    int state=i.getIntExtra(BluetoothProfile.EXTRA_STATE,-1);
                    if(state==BluetoothProfile.STATE_CONNECTED){reconnect.wasConnected=true;reconnect.status="HID подключён";}
                    else if(state==BluetoothProfile.STATE_DISCONNECTED&&reconnect.wasConnected){reconnect.wasConnected=false;reconnect.start();}
                }
            }
        }
    };
    @Override protected void onServiceConnected(){
        super.onServiceConnected();
        if(active==this)return;
        prefs=settings(this);audio=(AudioManager)getSystemService(AUDIO_SERVICE);
        active=this;
        prefs.registerOnSharedPreferenceChangeListener(changes);
        IntentFilter f=new IntentFilter(Intent.ACTION_SCREEN_ON);
        f.addAction(BluetoothAdapter.ACTION_STATE_CHANGED);
        f.addAction("android.bluetooth.input.profile.action.CONNECTION_STATE_CHANGED");
        registerReceiver(receiver,f);
        reconnect.start();
    }
    @Override public void onAccessibilityEvent(AccessibilityEvent e){}
    @Override public void onInterrupt(){}
    @Override public boolean onUnbind(Intent i){
        cleanup();return super.onUnbind(i);
    }
    @Override public void onDestroy(){cleanup();super.onDestroy();}
    private void cleanup(){
        if(active!=this)return;
        active=null;learn=-1;consumed.clear();
        prefs.unregisterOnSharedPreferenceChangeListener(changes);
        unregisterReceiver(receiver);
        reconnect.stop("Служба остановлена");
    }
    @Override protected boolean onKeyEvent(KeyEvent e){
        if(prefs==null||active!=this)return false;
        String token=e.getDeviceId()+":"+e.getKeyCode()+":"+e.getDownTime();
        if(e.getAction()==KeyEvent.ACTION_UP)return consumed.remove(token)!=null;
        if(e.getAction()!=KeyEvent.ACTION_DOWN)return false;
        Integer prior=consumed.get(token);
        if(prior!=null){
            if(e.getRepeatCount()>0&&(prior==0||prior==1))perform(prior);
            return true;
        }
        if(e.getRepeatCount()!=0)return false;
        String selected=prefs.getString(DEVICE,"");
        if(selected.length()==0||!selected.equals(descriptor(e)))return false;
        int code=e.getKeyCode();lastKey=code;
        if(code==KeyEvent.KEYCODE_POWER||code==KeyEvent.KEYCODE_HOME||code==KeyEvent.KEYCODE_BACK)return false;
        if(learn>=0&&SystemClock.uptimeMillis()<=learnUntil&&code!=KeyEvent.KEYCODE_UNKNOWN){
            int slot=learn;learn=-1;
            SharedPreferences.Editor edit=prefs.edit();
            for(int n=0;n<KEYS.length;n++)if(n!=slot&&prefs.getInt(KEYS[n],DEFAULTS[n])==code)edit.putInt(KEYS[n],-1);
            edit.putInt(KEYS[slot],code).apply();
            consumed.put(token,-1);toast(this,"Назначено: "+LABELS[slot]+" · код "+code);return true;
        }
        learn=-1;
        for(int n=0;n<KEYS.length;n++){
            if(code==prefs.getInt(KEYS[n],DEFAULTS[n])){
                // Standard media keys pass through Android unless deliberately remapped.
                if(n>=3&&code==DEFAULTS[n])return false;
                if(!perform(n))return false;
                if(consumed.size()>128)consumed.clear();
                consumed.put(token,n);return true;
            }
        }
        return false;
    }
    private boolean perform(int action){
        // No changes on boot/reconnection; only physical user input changes audio.
        if(audio==null)return false;
        try{
            if(action==0||action==1){
                audio.adjustStreamVolume(AudioManager.STREAM_MUSIC,action==0?AudioManager.ADJUST_RAISE:AudioManager.ADJUST_LOWER,0);
            }else if(action==2){
                int current=audio.getStreamVolume(AudioManager.STREAM_MUSIC);
                if(current>0){lastMedia=current;audio.setStreamVolume(AudioManager.STREAM_MUSIC,0,0);}
                else audio.setStreamVolume(AudioManager.STREAM_MUSIC,Math.min(lastMedia,audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)),0);
            }else{
                // API18 has no public dispatchMediaKeyEvent. Do not steal media commands.
                return false;
            }
            return true;
        }catch(RuntimeException failure){return false;}
    }
    private final class HidReconnect {
        private static final int HID_HOST=4;
        private BluetoothAdapter adapter;
        private BluetoothProfile proxy;
        private boolean running,wasConnected;
        private int attempts;
        private int generation;
        private String status="Ожидание";
        private final Runnable tick=new Runnable(){public void run(){attempt();}};
        void start(){
            stop("Ожидание");
            if(prefs==null||!prefs.getBoolean(AUTO,false)){status="Автоподключение выключено";return;}
            if(Build.VERSION.SDK_INT!=18&&Build.VERSION.SDK_INT!=19){status="Автоподключение HID: только эксперимент API 18–19";return;}
            try{
                adapter=BluetoothAdapter.getDefaultAdapter();
                if(adapter==null||!adapter.isEnabled()){status="Bluetooth выключен или недоступен";return;}
                if(target()==null){status="Сначала выберите сопряжённую крутилку";return;}
                running=true;attempts=0;status="Ожидание HID-профиля";
                final int current=++generation;
                handler.postDelayed(tick,4000);
                boolean requested=adapter.getProfileProxy(AccessoryService.this,new BluetoothProfile.ServiceListener(){
                    public void onServiceConnected(int profile,BluetoothProfile p){
                        if(profile!=HID_HOST||!running||generation!=current){close(p);return;}
                        proxy=p;handler.removeCallbacks(tick);handler.post(tick);
                    }
                    public void onServiceDisconnected(int profile){
                        if(generation==current){proxy=null;stop("HID-профиль недоступен");}
                    }
                },HID_HOST);
                if(!requested){stop("Прошивка не предоставила HID-профиль");return;}
            }catch(RuntimeException e){stop("HID-профиль недоступен");}
        }
        BluetoothDevice target(){
            if(adapter==null)return null;
            String address=prefs.getString(BT,"");
            for(BluetoothDevice d:adapter.getBondedDevices())if(address.equals(d.getAddress()))return d;
            return null;
        }
        void attempt(){
            if(!running)return;
            try{
                BluetoothDevice d=target();
                if(d==null||!adapter.isEnabled()){stop("Крутилка не сопряжена или Bluetooth выключен");return;}
                if(proxy!=null){
                    int state=proxy.getConnectionState(d);
                    if(state==BluetoothProfile.STATE_CONNECTED){
                        wasConnected=true;status="HID подключён";running=false;generation++;close(proxy);proxy=null;return;
                    }
                    if(state==BluetoothProfile.STATE_DISCONNECTED&&attempts<4){
                        // Hidden API on legacy Android. Failure is normal on vendor firmware.
                        Object result=proxy.getClass().getMethod("connect",BluetoothDevice.class).invoke(proxy,d);
                        status=Boolean.TRUE.equals(result)?"Подключение запрошено":"Прошивка отклонила подключение";
                    }
                }
                if(attempts>=4){stop("Нет HID-соединения; проверьте питание и настройки Bluetooth");return;}
                long[] delay={3000,5000,10000,20000};
                handler.postDelayed(tick,delay[attempts++]);
            }catch(Exception e){stop("Автоподключение недоступно на этой прошивке");}
        }
        void stop(String why){
            generation++;running=false;wasConnected=false;handler.removeCallbacks(tick);
            close(proxy);proxy=null;status=why;
        }
        void close(BluetoothProfile p){
            if(adapter!=null&&p!=null)try{adapter.closeProfileProxy(HID_HOST,p);}catch(RuntimeException ignored){}
        }
    }
    /** Settings are deliberately separate from the legacy form and its reset code. */
    public static void addSettings(final Activity a,LinearLayout page){
        final SharedPreferences p=settings(a);
        Button open=new Button(a);open.setText("Внешние регуляторы (USB / Bluetooth / 2,4 ГГц)");
        page.addView(open,new LinearLayout.LayoutParams(-1,-2));
        open.setOnClickListener(new View.OnClickListener(){public void onClick(View v){show(a,p);}});
    }
    private static void show(final Activity a,final SharedPreferences p){
        final ArrayList<String> entries=new ArrayList<String>();
        entries.add("Выбрать подключённый HID-регулятор");
        entries.add("Включить службу управления (спецвозможности)");
        entries.add("Настройки Bluetooth / первичное сопряжение");
        entries.add("Выбрать сопряжённую Bluetooth-крутилку");
        entries.add("Автоподключение (эксперимент): "+(p.getBoolean(AUTO,false)?"вкл":"выкл"));
        for(int n=0;n<3;n++)entries.add("Обучить: "+LABELS[n]+" ("+p.getInt(KEYS[n],DEFAULTS[n])+")");
        entries.add("Сброс назначений");
        entries.add("Забыть регулятор");
        String status=active==null?"Служба не запущена":active.reconnect.status+" · последний код: "+active.lastKey;
        String name=p.getString(DEVICE,"").length()==0?"Не выбран":"Выбран, не подключён";
        for(int id:InputDevice.getDeviceIds()){
            InputDevice d=InputDevice.getDevice(id);
            if(d!=null&&d.getDescriptor().equals(p.getString(DEVICE,"")))name=d.getName();
        }
        new AlertDialog.Builder(a).setTitle("Внешний регулятор: "+name+"\n"+status)
            .setItems(entries.toArray(new String[entries.size()]),new DialogInterface.OnClickListener(){
                public void onClick(DialogInterface dialog,int which){
                    if(which==0)selectInput(a,p);
                    else if(which==1)launch(a,Settings.ACTION_ACCESSIBILITY_SETTINGS);
                    else if(which==2)launch(a,Settings.ACTION_BLUETOOTH_SETTINGS);
                    else if(which==3)selectBluetooth(a,p);
                    else if(which==4){p.edit().putBoolean(AUTO,!p.getBoolean(AUTO,false)).apply();show(a,p);}
                    else if(which>=5&&which<=7){
                        if(active==null||p.getString(DEVICE,"").length()==0){toast(a,"Выберите HID и включите службу");return;}
                        active.learn=which-5;active.learnUntil=SystemClock.uptimeMillis()+15000;
                        toast(a,"Поверните или нажмите крутилку в течение 15 секунд");
                    }else if(which==8){if(active!=null)active.learn=-1;SharedPreferences.Editor ed=p.edit();for(String key:KEYS)ed.remove(key);ed.apply();}
                    else if(which==9){if(active!=null)active.learn=-1;SharedPreferences.Editor ed=p.edit().remove(DEVICE).remove(BT).putBoolean(AUTO,false);for(String key:KEYS)ed.remove(key);ed.apply();}
                }
            }).setNegativeButton("Закрыть",null).show();
    }
    private static void selectInput(final Activity a,final SharedPreferences p){
        final ArrayList<InputDevice> devices=new ArrayList<InputDevice>();ArrayList<String> names=new ArrayList<String>();
        for(int id:InputDevice.getDeviceIds()){
            InputDevice d=InputDevice.getDevice(id);
            if(d!=null&&!d.isVirtual()){devices.add(d);names.add(d.getName()+" · "+d.getDescriptor());}
        }
        if(devices.isEmpty()){toast(a,"Android не обнаружил устройство ввода");return;}
        new AlertDialog.Builder(a).setTitle("Выберите только внешнюю крутилку")
            .setItems(names.toArray(new String[names.size()]),new DialogInterface.OnClickListener(){
                public void onClick(DialogInterface d,int n){
                    String descriptor=devices.get(n).getDescriptor();
                    SharedPreferences.Editor ed=p.edit().putString(DEVICE,descriptor);
                    if(!descriptor.equals(p.getString(DEVICE,"")))for(String key:KEYS)ed.remove(key);
                    if(active!=null)active.learn=-1;
                    ed.apply();show(a,p);
                }
            }).setNegativeButton("Отмена",null).show();
    }
    private static void selectBluetooth(final Activity a,final SharedPreferences p){
        BluetoothAdapter adapter=BluetoothAdapter.getDefaultAdapter();
        if(adapter==null||!adapter.isEnabled()){toast(a,"Bluetooth выключен или недоступен");return;}
        final ArrayList<BluetoothDevice> devices=new ArrayList<BluetoothDevice>();ArrayList<String> names=new ArrayList<String>();
        try{for(BluetoothDevice d:adapter.getBondedDevices()){devices.add(d);names.add(d.getName()+" · "+d.getAddress());}}
        catch(RuntimeException e){toast(a,"Список Bluetooth недоступен");return;}
        if(devices.isEmpty()){toast(a,"Сначала выполните сопряжение");return;}
        new AlertDialog.Builder(a).setTitle("Выберите только сопряжённую Bluetooth-крутилку")
            .setItems(names.toArray(new String[names.size()]),new DialogInterface.OnClickListener(){
                public void onClick(DialogInterface dialog,int n){p.edit().putString(BT,devices.get(n).getAddress()).apply();show(a,p);}
            }).setNegativeButton("Отмена",null).show();
    }
    private static void launch(Activity a,String action){try{a.startActivity(new Intent(action));}catch(RuntimeException e){toast(a,"Настройки недоступны на этой прошивке");}}
    private static void toast(Context a,String text){Toast.makeText(a,text,Toast.LENGTH_LONG).show();}
}

