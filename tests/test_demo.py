import asyncio, unittest
from pinnacle_desktop.notify_demo import Sink, DBusError
from dbus_fast import Variant

class Demo(unittest.IsolatedAsyncioTestCase):
    async def test_events(self):
        events = []
        s = Sink(lambda *a: events.append(a))
        def send(i, ms):
            return Sink.Notify.__wrapped__(s,"hidden",i,"","secret","private",[],{"urgency":Variant("y",1)},ms)
        n = send(0, 1)
        self.assertEqual(n, 1)
        self.assertEqual(send(n, 0), n)
        await asyncio.sleep(.02)
        self.assertIn(n,s.active)
        s.CloseNotification(n)
        with self.assertRaises(DBusError):
            s.CloseNotification(n)
        send(0,1)
        await asyncio.sleep(.02)
        self.assertEqual(events,[("received",1,1),("replaced",1,1),("closed",1,3),
                                 ("received",2,1),("closed",2,1)])
