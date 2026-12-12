# 人狼 x 囚人のジレンマ シンプル版
# 10人の中に犯人が1人。毎ラウンド
# 投票で1人を追い出す。
# 「だれが濡れ衣を着せられやすいか」
# を数字で見るシミュレーション。
#
# 使い方:
#   python3 jinrou_simple.py
#   python3 jinrou_simple.py --seed 7
#   python3 jinrou_simple.py --runs 5000

import argparse
import random

# ----- 役割ごとの数字 (0〜1) -----
# hate    : 嫌われやすさ(疑われやすさ)
# hide    : 犯人のとき証拠をかくす力
# confess : 疑われたとき自白しやすさ
# push    : 他人に疑いをなすりつける力
# swayed  : 人の声に流されやすさ
# confuse : 頭が混乱して判断がぶれる度合い
ROLES = {
    "Governor": dict(
        n=1, hate=0.6, hide=0.9,
        confess=0.1, push=0.5,
        swayed=0.2, confuse=0.2),
    "Louder": dict(
        n=2, hate=0.2, hide=0.8,
        confess=0.1, push=0.8,
        swayed=0.1, confuse=0.2),
    "Minion": dict(
        n=3, hate=0.1, hide=0.2,
        confess=0.8, push=0.0,
        swayed=0.8, confuse=0.3),
    "Influencer": dict(
        n=1, hate=0.2, hide=0.5,
        confess=0.2, push=0.2,
        swayed=0.1, confuse=0.1),
    "Stressor": dict(
        n=2, hate=0.3, hide=0.3,
        confess=0.5, push=0.1,
        swayed=0.6, confuse=0.6),
    "Oppressor": dict(
        n=1, hate=0.5, hide=0.3,
        confess=0.3, push=0.6,
        swayed=0.3, confuse=0.4),
}

LAST = 3  # 残り3人になったら犯人の逃げ切り


def make_people():
    """10人をつくって、犯人を1人えらぶ"""
    people = []
    for role, v in ROLES.items():
        for i in range(v["n"]):
            name = role
            if v["n"] > 1:
                name = role + str(i + 1)
            people.append({
                "name": name,
                "role": role,
                "start": role,  # 最初の役割
                "stress": 0.0,
                # 外の世界とのつながり
                "outside": 1.0,
                "criminal": False,
            })
    # 犯人はランダムに1人
    random.choice(people)["criminal"] = True
    return people


def stat(p, key):
    """その人の役割の数字をとり出す"""
    return ROLES[p["role"]][key]


def accuse(people, rnd, log):
    """声の大きい人が、だれかを名指しする"""
    blame = {p["name"]: 0.0 for p in people}
    # Louderの声は、群れが育つと弱くなる
    loud = max(0.2, 1.0 - 0.2 * rnd)
    for p in people:
        power = stat(p, "push")
        if power < 0.4:
            continue  # 名指ししない人
        others = [q for q in people if q is not p]
        gov = [q for q in others
               if q["role"] == "Governor"]
        if p["role"] == "Oppressor" and gov:
            # 恨みはGovernorへ向かう
            target = gov[0]
        else:
            # 嫌われ者をねらう
            w = [stat(q, "hate") + 0.1
                 for q in others]
            target = random.choices(
                others, weights=w)[0]
        if p["role"] == "Louder":
            power = power * loud
        blame[target["name"]] += power
        # 名指しされた人にストレスがたまる
        target["stress"] += power * 0.3
        log.append(f"  {p['name']} → "
                   f"{target['name']} を名指し")
    return blame


def vote(people, blame):
    """全員が「一番あやしい人」に1票入れる"""
    votes = {p["name"]: 0 for p in people}
    for v in people:
        # ストレスが多いほど判断がぶれる
        shake = 0.2 + stat(v, "confuse")
        shake += v["stress"] * 0.5
        best, best_score = None, -99
        for t in people:
            if t is v:
                continue
            s = stat(t, "hate")
            # 犯人は少し証拠を残すが
            # かくすのがうまい人は逆に
            # 「正直そう」に見える
            if t["criminal"]:
                h = stat(t, "hide")
                s += 0.5 * (1 - h) - 0.3 * h
            # 名指しの声に流される
            s += blame[t["name"]] * stat(
                v, "swayed")
            s += random.uniform(-shake, shake)
            if s > best_score:
                best, best_score = t, s
        # つながりのある交渉役は2票分
        w = 1
        if v["role"] == "Influencer":
            w = 2
        votes[best["name"]] += w
    return votes


def update_influencer(people, log):
    """外とのつながりが切れると
    InfluencerはLouderに変わる"""
    for p in people:
        if p["role"] != "Influencer":
            continue
        # 人数が減るほど、早く弱る
        lost = 10 - len(people)
        p["outside"] -= 0.1 + 0.075 * lost
        if p["outside"] < 0.3:
            p["role"] = "Louder"
            log.append(f"  {p['name']} は外との"
                       "つながりが切れてLouder化")


def play(show=False):
    """1ゲーム遊んで、結果を返す"""
    people = make_people()
    crim = [p for p in people
            if p["criminal"]][0]
    start_role = crim["start"]
    wrong = []  # 濡れ衣で追い出された人の役割
    rnd = 0
    result = "逃げ切り"
    while len(people) > LAST:
        rnd += 1
        log = [f"--- ラウンド{rnd} "
               f"(残り{len(people)}人) ---"]
        blame = accuse(people, rnd, log)
        votes = vote(people, blame)
        top = max(votes.values())
        cands = [p for p in people
                 if votes[p["name"]] == top]
        out = random.choice(cands)  # 同点はくじ
        people.remove(out)
        log.append(f"  投票の結果: {out['name']}"
                   f" が追放 ({top}票)")
        if out["criminal"]:
            log.append("  → 犯人だった!")
            result = "逮捕"
        else:
            log.append("  → 無実だった(濡れ衣)")
            wrong.append(out["start"])
            # 2票以上集めた犯人は自白するかも
            got = votes[crim["name"]]
            if got >= 2 and random.random() < \
                    stat(crim, "confess"):
                log.append(f"  {crim['name']} が"
                           "こわくなって自白!")
                result = "自白"
        if result == "逃げ切り":
            update_influencer(people, log)
        if show:
            print("\n".join(log))
        if result != "逃げ切り":
            break
    if show:
        print(f"\n犯人は {crim['name']}。"
              f"結果: {result}")
    return {"result": result, "rounds": rnd,
            "wrong": wrong, "crim": start_role}


def summary(runs):
    """たくさん回して、役割ごとに集計する"""
    caught = 0
    total_rounds = 0
    wrong = {r: 0 for r in ROLES}
    crim_n = {r: 0 for r in ROLES}
    crim_caught = {r: 0 for r in ROLES}
    for _ in range(runs):
        g = play()
        total_rounds += g["rounds"]
        crim_n[g["crim"]] += 1
        if g["result"] != "逃げ切り":
            caught += 1
            crim_caught[g["crim"]] += 1
        for r in g["wrong"]:
            wrong[r] += 1
    print(f"\n===== {runs}回のまとめ =====")
    print(f"犯人がつかまった: "
          f"{caught / runs:.0%}")
    print(f"平均ラウンド数: "
          f"{total_rounds / runs:.1f}")
    print("\n[1人あたり 濡れ衣で追放された回数]")
    for r, v in ROLES.items():
        per = wrong[r] / (v["n"] * runs)
        print(f"  {r}: {per:.2f}")
    print("\n[犯人だったとき つかまった割合]")
    for r in ROLES:
        if crim_n[r] == 0:
            continue
        rate = crim_caught[r] / crim_n[r]
        print(f"  {r}: {rate:.0%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int)
    ap.add_argument("--runs", type=int,
                    default=1000)
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)  # 同じ結果を再現
    print("===== 1ゲームの様子 =====")
    play(show=True)
    summary(a.runs)


if __name__ == "__main__":
    main()
