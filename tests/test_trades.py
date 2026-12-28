"""sc_trades: buys and sales at the commodity terminals. The lines are the game's, every id and name in them is made up."""
import json
import os
import tempfile
import unittest
from datetime import datetime

import sc_stats
import sc_trades as T

GAS, METAL = "11111111-2222-4333-8444-555555555555", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
HEAD = "<%s.120Z> [Notice] <CEntityComponentCommodityUIProvider::"
TAIL = " [Team_CoreGameplayFeatures][Shops][UI]"


def ts(m, s=0):
    return f"2030-01-01T{10 + m // 60:02d}:{m % 60:02d}:{s:02d}"


def buy(t, goods, scu, price):
    return (HEAD % t + f"SendCommodityBuyRequest> Sending SShopCommodityBuyRequest - playerId[200000000001] shopId[900000000001] shopName[SCShop_Admin] "
            f"kioskId[900000000002] price[{price}.000000] shopPricePerCentiSCU[22.143406] resourceGUID[{goods}] autoLoading[1] "
            f"quantity[{scu * 100:.6f} cSCU] Cargo Box Data: boxSize[32.000000] | unitAmount[6]" + TAIL)


def sell(t, goods, scu, amount):
    return (HEAD % t + f"SendCommoditySellRequest> Sending SShopCommoditySellRequest - playerId[200000000001] shopId[900000000003] shopName[SCShop_Admin] "
            f"kioskId[900000000004] amount[{amount}.000000] resourceGUID[{goods}] autoLoading[1] quantity[{scu}] transactionMode[CargoGrid] "
            f"Cargo Box Data:  [boxSize[4] | unitAmount[95]]" + TAIL)


def refused(t, kind):
    return (f"<{t}.900Z> [Error] <CEntityComponentCommodityUIProvider::RmToken_CommodityTransactionResponse> Commodity Transaction Response Error - "
            f"playerId[200000000001] result[InsuffientStock] type[{kind}] [Team_CoreGameplayFeatures][Shops]")


def opened(t, code):
    return f"<{t}.000Z> [Notice] <RequestLocationInventory> Player[Pilot_A] requested inventory for Location[{code}] [Team]"


def seat(t, cls):
    return f"<{t}.000Z> [Notice] <Vehicle Control Flow> granted control token for '{cls}_900000000009' [Team]"


def sec(a, b):
    return round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())


def rows(*lines):
    log = T.TradeLog()
    for x in lines:
        log.feed(x, x[1:20])
    return log.result(ts(0), sec)


def session(*lines, patch="5.0", start=datetime(2030, 1, 1, 17)):
    return {"start": start, "patch": patch, "trades": rows(*lines)}


class Reading(unittest.TestCase):
    def test_a_buy_counts_in_hundredths_and_a_sale_in_scu(self):
        r = rows(opened(ts(1), "RR_HUR_L4"), seat(ts(2), "DRAK_Caterpillar"), buy(ts(3), GAS, 192, 422694), sell(ts(26), GAS, 192, 530794))
        self.assertEqual([x[:7] for x in r], [[180, "B", GAS, 192.0, 422694, "RR_HUR_L4", "DRAK_Caterpillar"],
                                              [1560, "S", GAS, 192.0, 530794, "RR_HUR_L4", "DRAK_Caterpillar"]])

    def test_a_refused_request_is_dropped(self):
        r = rows(sell(ts(1), GAS, 12, 100), sell(ts(2), GAS, 1, 50), refused(ts(2, 1), "Selling"), buy(ts(3), GAS, 1, 9), refused(ts(3, 6), "Buying"))
        self.assertEqual([(x[1], x[3]) for x in r], [("S", 12.0)])

    def test_an_error_long_after_or_of_the_other_kind_drops_nothing(self):
        self.assertEqual(len(rows(sell(ts(1), GAS, 12, 100), refused(ts(1, 30), "Selling"))), 1)
        self.assertEqual(len(rows(sell(ts(1), GAS, 12, 100), refused(ts(1, 2), "Buying"))), 1)

    def test_nonsense_amounts_are_dropped(self):
        self.assertEqual(rows(buy(ts(1), GAS, 6155723439018, 53550), buy(ts(1), GAS, 0, 53550)), [])

    def test_scan_log_keeps_them(self):
        lines = [f"<{ts(0)}.000Z> Log started", f"<{ts(0, 5)}.000Z> [Notice] <Legacy login response> Handle[Pilot_A]", buy(ts(5), GAS, 10, 1000), sell(ts(9), GAS, 10, 1500)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "Game.log")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            s = sc_stats.scan_log(p)
        self.assertEqual([x[1] for x in s["trades"]], ["B", "S"])
        self.assertEqual(json.loads(json.dumps(s["trades"])), s["trades"])          # as the archive keeps it


class Book(unittest.TestCase):
    def test_a_trade(self):
        b = T.book([session(buy(ts(3), GAS, 192, 422694), sell(ts(26), GAS, 192, 530794))])
        t, = b["trades"]
        self.assertEqual((t["q"], t["cost"], t["got"], t["secs"], t["at"]), (192, 422694, 530794, 1380, "2030-01-01T17:26"))
        self.assertEqual((b["left"], b["found"]), ([], []))

    def test_a_part_sale_takes_its_part_of_the_cost(self):
        b = T.book([session(buy(ts(3), GAS, 100, 1000), sell(ts(26), GAS, 25, 500))])
        self.assertEqual((b["trades"][0]["cost"], b["left"][0]["q"], b["left"][0]["cost"], b["left"][0]["traded"]), (250, 75, 750, True))

    def test_the_oldest_buy_goes_first_and_one_sale_can_take_two(self):
        b = T.book([session(buy(ts(1), GAS, 10, 100), buy(ts(2), GAS, 10, 300), sell(ts(26), GAS, 15, 600))])
        self.assertEqual((b["trades"][0]["cost"], b["left"][0]["cost"]), (250, 150))

    def test_a_load_sold_in_pieces_is_one_trade(self):
        b = T.book([session(buy(ts(1), GAS, 10, 100), opened(ts(5), "RR_X"), sell(ts(26), GAS, 4, 80), sell(ts(27), GAS, 6, 120))])
        self.assertEqual([(t["q"], t["cost"], t["got"], t["secs"]) for t in b["trades"]], [(10, 100, 200, 1560)])

    def test_two_loads_stay_two_trades(self):
        b = T.book([session(buy(ts(1), GAS, 10, 100), sell(ts(26), GAS, 10, 200), buy(ts(30), GAS, 10, 100), sell(ts(50), GAS, 10, 200))])
        self.assertEqual(len(b["trades"]), 2)

    def test_goods_sold_without_a_buy_are_no_trade(self):
        b = T.book([session(sell(ts(1), GAS, 12, 1000), buy(ts(5), GAS, 5, 100))])
        self.assertEqual((b["trades"], b["found"][0]["got"], b["left"][0]["traded"]), ([], 1000, False))

    def test_more_sold_than_bought_is_split(self):
        b = T.book([session(buy(ts(1), GAS, 5, 100), sell(ts(5), GAS, 20, 1000))])
        self.assertEqual((b["trades"][0]["got"], b["found"][0]["q"], b["found"][0]["got"]), (250, 15, 750))

    def test_a_buy_from_weeks_ago_has_nothing_to_do_with_a_sale(self):
        late = [dict(session(sell(ts(5), GAS, 5, 900)), start=datetime(2030, 2, 1, 17))]
        late[0]["trades"][0][7] = "2030-02-01T10:05:00"
        b = T.book([session(buy(ts(1), GAS, 5, 100))] + late)
        self.assertEqual((len(b["trades"]), len(b["left"]), len(b["found"])), (0, 1, 1))

    def test_bought_in_one_session_and_sold_in_the_next(self):
        a, c = session(buy(ts(1), GAS, 5, 100)), session(sell(ts(59), GAS, 5, 900), patch="5.1", start=datetime(2030, 1, 1, 17))
        self.assertEqual([(t["patch"], t["got"]) for t in T.book([c, a])["trades"]], [("5.1", 900)])

    def test_a_log_kept_twice_counts_once(self):
        s = session(buy(ts(3), GAS, 192, 422694), sell(ts(26), GAS, 192, 530794))
        self.assertEqual((len(T.book([s, dict(s)])["trades"]), T.book([s, dict(s)])["left"]), (1, []))

    def test_old_sessions_without_the_field(self):
        self.assertEqual(T.book([{"start": datetime(2030, 1, 1), "patch": "4.0"}]), {"trades": [], "left": [], "found": []})
        self.assertIsNone(T.page([], lambda c, p: c, lambda c: c))


class Names(unittest.TestCase):
    def test_every_goods_id_has_a_name_and_a_crate(self):
        g = T.cargo()["goods"]
        self.assertGreater(len(g), 150)
        self.assertTrue(all(n and "_commodity_" in c for n, c in g.values()))
        self.assertEqual([g[k][0] for k in ("9e65a7bd-adcf-4129-9ef5-26f4fe13f85b", "42a961ba-0039-41d3-a020-989410a2958c")], ["Methane", "Ship Ammunition - Size 4"])

    def test_an_unknown_id_says_so(self):
        p = T.page([session(opened(ts(0), "RR_X"), buy(ts(1), METAL, 5, 100))], lambda c, _p: "At " + c, lambda c: c)
        self.assertEqual((p["left"][0]["n"], p["left"][0]["frm"], p["left"][0]["ship"]), ("Unknown Goods", "At RR_X", ""))


class Marks(unittest.TestCase):
    def test_only_known_marks_are_kept(self):
        self.assertEqual(T.clean_marks({"A": {"x": "use", "y": "no", 3: "use"}, "B": 5}), {"A": {"x": "use"}})
        self.assertEqual(T.clean_marks(None), {})

    def test_a_backup_adds_and_never_overwrites(self):
        self.assertEqual(T.merge_marks({"A": {"x": "use"}}, {"A": {"x": "lost", "y": "lost"}, "B": {"z": "use"}}),
                         {"A": {"x": "use", "y": "lost"}, "B": {"z": "use"}})

    def test_one_change_at_a_time(self):
        m = T.change_marks({"A": {"x": "use"}, "B": {"q": "use"}}, "A", ["y", "z"], "lost")
        self.assertEqual(m, {"A": {"x": "use", "y": "lost", "z": "lost"}, "B": {"q": "use"}})
        self.assertEqual(T.change_marks(m, "A", ["x", "y"], "")["A"], {"z": "lost"})
        for bad in (("", ["x"], "use"), ("A", [], "use"), ("A", "x", "use"), ("A", ["x"], "gone"), ("A", [5], "use"), (None, ["x"], "use")):
            self.assertIsNone(T.change_marks({}, *bad), bad)

    def test_they_ride_along_in_the_preferences(self):
        self.assertIn("trades", sc_stats.PREF_KEYS)
        self.assertEqual(sc_stats.merge_prefs({"trades": {"A": {"x": "use"}}}, {"trades": {"A": {"y": "lost"}}})["trades"], {"A": {"x": "use", "y": "lost"}})

    def test_an_id_does_not_depend_on_the_time_zone(self):
        a = session(buy(ts(1), GAS, 5, 100)); b = session(buy(ts(1), GAS, 5, 100), start=datetime(2030, 1, 1, 3))
        self.assertEqual(T.book([a])["left"][0]["id"], T.book([b])["left"][0]["id"])


if __name__ == "__main__":
    unittest.main()
