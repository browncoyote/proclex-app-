package app.proclex.panel

import android.annotation.SuppressLint
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothGatt
import android.bluetooth.BluetoothGattCallback
import android.bluetooth.BluetoothGattCharacteristic
import android.bluetooth.BluetoothGattDescriptor
import android.bluetooth.BluetoothProfile
import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.util.ArrayDeque
import java.util.UUID

/**
 * Minimal client for the Meshtastic firmware's Bluetooth API: write ToRadio, drain FromRadio.
 * The radio accepts one client at a time, so close the Meshtastic app's connection first.
 * Not run on hardware by its author.
 */
@SuppressLint("MissingPermission")
class Ble(private val ctx: Context, private val emit: (String) -> Unit) {
    private val svc = UUID.fromString("6ba1b218-15a8-461f-9fa8-5dcae273eafd")
    private val toId = UUID.fromString("f75c76d2-129e-4dad-a1dd-7866124401e7")
    private val fromId = UUID.fromString("2c55e69e-4993-11ed-b878-0242ac120002")
    private val numId = UUID.fromString("ed9da18c-a800-4f66-a670-aa7547e34453")
    private val cccd = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

    private var gatt: BluetoothGatt? = null
    private var toRadio: BluetoothGattCharacteristic? = null
    private var fromRadio: BluetoothGattCharacteristic? = null
    private var ready = false
    private val ops = ArrayDeque<() -> Unit>()
    private var busy = false

    @Synchronized private fun enqueue(op: () -> Unit) { ops.add(op); if (!busy) next() }
    @Synchronized private fun next() { val op = ops.poll(); if (op == null) { busy = false; return }; busy = true; op() }

    fun devices(): String {
        val a = JSONArray()
        try {
            BluetoothAdapter.getDefaultAdapter()?.bondedDevices?.forEach { a.put(JSONObject().put("name", it.name ?: "?").put("addr", it.address)) }
        } catch (e: SecurityException) { emit("error: Bluetooth permission denied") }
        return a.toString()
    }

    fun connect(addr: String) {
        close()
        val adapter = BluetoothAdapter.getDefaultAdapter() ?: return emit("error: no Bluetooth adapter")
        emit("connecting")
        try {
            gatt = adapter.getRemoteDevice(addr).connectGatt(ctx, false, cb, BluetoothDevice.TRANSPORT_LE)
        } catch (e: Exception) { emit("error: ${e.message}") }
    }

    fun close() {
        ready = false; ops.clear(); busy = false
        gatt?.close(); gatt = null; toRadio = null; fromRadio = null
    }

    fun send(hex: String): String {
        val g = gatt
        val c = toRadio
        if (!ready || g == null || c == null) return "error: radio not connected"
        if (hex.length % 2 != 0 || !hex.all { it in '0'..'9' || it in 'a'..'f' }) return "error: bad packet"
        val bytes = ByteArray(hex.length / 2) { hex.substring(it * 2, it * 2 + 2).toInt(16).toByte() }
        enqueue {
            c.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
            c.value = bytes
            if (!g.writeCharacteristic(c)) next()
        }
        return "ok"
    }

    private fun wantConfig(): ByteArray {   // ToRadio { want_config_id = <random> }
        var n = (1..0x7FFFFFFF).random()
        val out = mutableListOf<Byte>(0x18)
        while (true) {
            val b = n and 0x7F; n = n ushr 7
            if (n != 0) out.add((b or 0x80).toByte()) else { out.add(b.toByte()); break }
        }
        return out.toByteArray()
    }

    private fun drain() = enqueue { val g = gatt; val c = fromRadio; if (g == null || c == null || !g.readCharacteristic(c)) next() }

    private val cb = object : BluetoothGattCallback() {
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, newState: Int) {
            if (newState == BluetoothProfile.STATE_CONNECTED) g.discoverServices()
            else if (newState == BluetoothProfile.STATE_DISCONNECTED) { close(); emit("closed") }
        }
        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            val s = g.getService(svc)
            toRadio = s?.getCharacteristic(toId); fromRadio = s?.getCharacteristic(fromId)
            if (toRadio == null || fromRadio == null) { emit("error: Meshtastic service not found on this device"); return }
            if (!g.requestMtu(512)) onMtuChanged(g, 23, 0)
        }
        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) {
            val num = g.getService(svc)?.getCharacteristic(numId)
            if (num != null) enqueue {
                g.setCharacteristicNotification(num, true)
                val d = num.getDescriptor(cccd)
                d.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE
                if (!g.writeDescriptor(d)) next()
            }
            enqueue { val c = toRadio!!; c.writeType = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT; c.value = wantConfig(); if (!g.writeCharacteristic(c)) next() }
            drain()
        }
        override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, status: Int) = next()
        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) {
            if (status != BluetoothGatt.GATT_SUCCESS) emit("error: write failed ($status)")
            next()
        }
        override fun onCharacteristicRead(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) {
            val v = c.value
            if (v != null && v.isNotEmpty()) drain() else if (!ready) { ready = true; emit("ready") }
            next()
        }
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) { if (ready) drain() }
    }
}
