package dev.peanuts.build;

import android.content.ComponentName;
import android.content.Context;
import android.content.ServiceConnection;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Message;
import android.os.Messenger;
import android.os.RemoteException;
import dev.nxnative.android.BuildConfig;
import dev.nxnative.android.DlcAssets;
import dev.nxnative.android.DlcContainers;
import dev.nxnative.android.DlcStore;
import dev.peanuts.mods.ModShaders;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** Runs only the add-on's affected stages in the packer's isolated process. Worker threads only. */
final class DlcProcessor {
    private DlcProcessor() {}
    static void check(Context context, String id, File pack, File container) throws Exception {
        if (Looper.myLooper() == Looper.getMainLooper()) throw new IllegalStateException("DLC processing needs a worker thread");
        Context app = context.getApplicationContext();
        File assets = DlcStore.assets(container.getParentFile(), container.getName());
        File generation = new File(assets, "gen-" + UUID.randomUUID());
        if (!generation.mkdirs()) throw new IOException("Cannot create DLC work folder");
        String stamp = DlcAssets.fingerprint(pack, DlcContainers.library(pack, id), BuildConfig.NX_DMSH_VK_CHAIN);
        ArrayList<String> libraries = DlcAssets.checkedLibraries(container.getParentFile(), pack, id, BuildConfig.NX_DMSH_VK_CHAIN, container.getName());
        String request = UUID.randomUUID().toString();
        CountDownLatch done = new CountDownLatch(1);
        String[] failure = {"DLC processing stopped before answering"};
        Messenger[] service = new Messenger[1];
        Messenger reply = new Messenger(new Handler(Looper.getMainLooper(), m -> {
            if (m.what != 7) return false;
            Bundle data = m.getData();
            failure[0] = data.getInt(ModShaders.KEY_CODE, 1) == 0 ? null : data.getString(ModShaders.KEY_LINE, "DLC processing failed");
            done.countDown();
            return true;
        }));
        ServiceConnection connection = new ServiceConnection() {
            @Override public void onServiceConnected(ComponentName name, IBinder binder) {
                service[0] = new Messenger(binder);
                Bundle data = new Bundle();
                data.putString(ModShaders.KEY_TITLE, id);
                data.putString(ModShaders.KEY_PACK, pack.getPath());
                data.putString("dlc_container", container.getPath());
                data.putString("dlc_request", request);
                data.putStringArrayList("dlc_libraries", libraries);
                data.putStringArrayList(ModShaders.KEY_MODS, new ArrayList<>(java.util.List.of(generation.getPath())));
                Message message = Message.obtain(null, 6); message.setData(data); message.replyTo = reply;
                try { service[0].send(message); }
                catch (RemoteException e) { failure[0] = e.toString(); done.countDown(); }
            }
            @Override public void onServiceDisconnected(ComponentName name) { done.countDown(); }
            @Override public void onNullBinding(ComponentName name) { done.countDown(); }
            @Override public void onBindingDied(ComponentName name) { done.countDown(); }
        };
        boolean bound = app.bindService(Upstream.packBind(app), connection, Context.BIND_AUTO_CREATE);
        if (!bound) throw new IOException("The DLC processor could not start");
        try {
            if (!done.await(30, TimeUnit.MINUTES)) throw new IOException("DLC processing did not finish; the previous contents are kept");
            if (failure[0] != null) throw new IOException(failure[0] + ". The previous contents are kept. See the DLC processing log.");
            DlcAssets.publish(assets, generation, stamp, BuildConfig.NX_DMSH_VK_CHAIN);
        } finally {
            if (done.getCount() != 0 && service[0] != null) {
                Message stop = Message.obtain(null, 8); Bundle data = new Bundle(); data.putString("dlc_request", request); stop.setData(data);
                try { service[0].send(stop); } catch (RemoteException ignored) { }
            }
            app.unbindService(connection);
        }
    }
}
