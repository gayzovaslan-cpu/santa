#include <bits/stdc++.h>
using namespace std;
using N = long long;
struct Op {
  char op;
  N a, b, v;
};
using Plan = vector<Op>;
struct State {
  N n;
  int cost;
  double rank;
  Plan reverse;
};
struct Machine {
  N limit;
  vector<N> reg;
  set<N> goals;
  Plan code;
  unordered_map<N, Op> one;
  int base, width;
  vector<N> order;
  double weight = 0.48;
  bool global = false;
  unordered_map<N, int> utility;
  // Connections between targets reward results that unlock other goals.
  void connections() {
    utility.clear();
    for (N a : goals)
      for (N b : goals)
        if (a > b) {
          ++utility[a - b];
          if (a + b <= limit)
            ++utility[a + b];
          if (a % b == 0)
            ++utility[a / b];
        }
  }
  int benefit(N v) {
    auto it = utility.find(v);
    return it == utility.end() ? 0 : it->second;
  }
  // Meet the forward one-step index with inverse operations from n.
  Plan shortPath(N n) {
    if (one.count(n))
      return {one.at(n)};
    for (N a : reg)
      if (a) {
        auto finish = [&](N b, char op, bool swap = false) -> Plan {
          auto it = one.find(b);
          if (it == one.end())
            return {};
          return {it->second, {op, swap ? b : a, swap ? a : b, n}};
        };
        Plan p = finish(n - a, '+');
        if (p.empty())
          p = finish(n + a, '-', true);
        if (p.empty())
          p = finish(a - n, '-');
        if (p.empty() && n % a == 0)
          p = finish(n / a, '*');
        if (p.empty() && a % n == 0)
          p = finish(a / n, '/');
        if (p.empty() && n <= limit / a)
          p = finish(n * a, '/', true);
        if (!p.empty())
          return p;
      }
    return {};
  }
  bool pairs = false;
  Plan pairPlan() {
    // A single anchor can yield a whole group via cheap sums or differences.
    map<N, Plan> tails;
    for (N b : goals)
      for (N a : goals)
        if (a != b) {
          for (auto [v, op] :
               vector<pair<N, char>>{{abs(a - b), a > b ? '+' : '-'},
                                     {a + b, '-'},
                                     {a % b ? 0 : a / b, '*'},
                                     {b % a ? 0 : b / a, '/'}}) {
            auto it = one.find(v);
            if (it == one.end())
              continue;
            if (it->second.op != ' ')
              tails[b].push_back(it->second);
            tails[b].push_back(v == a + b ? Op{'-', v, b, a} : Op{op, b, v, a});
            break;
          }
        }
    N anchor = 0;
    int best = 0;
    for (auto &[v, ops] : tails) {
      int gain = 0;
      for (auto &o : ops)
        gain += goals.count(o.v) ? 4 : -1;
      if (gain > best) {
        best = gain;
        anchor = v;
      }
    }
    if (!anchor)
      return {};
    Plan p = search(anchor);
    for (auto &o : tails[anchor]) {
      if (p.size() >= 30 && !goals.count(o.v))
        break;
      p.push_back(o);
    }
    return p;
  }
  Plan joint() {
    // Prefer a cheap bridge: make one target, then use it to obtain another.
    for (N n : goals) {
      Plan p = shortPath(n);
      if (!p.empty())
        return p;
    }
    if (pairs)
      return pairPlan();
    N best = 0;
    int score = 0;
    for (N a : goals)
      for (N b : goals)
        if (a > b) {
          N delta = a - b;
          if (slot(delta) < 48)
            return search(b);
          if (one.count(delta) && benefit(delta) > score) {
            score = benefit(delta);
            best = delta;
          }
        }
    if (best) {
      for (N b : goals)
        if (goals.count(b + best)) {
          Plan p = search(b);
          return p;
        }
    }
    return {};
  }
  void execute(const Plan &p) {
    for (size_t i = 0; i < p.size(); i++) {
      set<N> keep;
      for (size_t j = i + 1; j < p.size(); j++) {
        keep.insert(p[j].a);
        keep.insert(p[j].b);
      }
      emit(p[i], keep);
    }
  }
  bool two_step;
  bool diverse = false;
  array<int, 48> last{};
  double priority(int i) {
    if (!diverse)
      return -double(reg[i]);
    if (reg[i] <= base)
      return 1e9;
    return last[i] + (benefit(reg[i]) ? 24 : 0) + (reg[i] <= 65536 ? 12 : 0);
  }
  int slot(N n) { return find(reg.begin(), reg.end(), n) - reg.begin(); }
  void emit(Op o, const set<N> &keep) {
    if (slot(o.v) < 48)
      return;
    int d = slot(0);
    if (d == 48) {
      for (int i = 0; i < 48; i++)
        if (!keep.count(reg[i]) && (d == 48 || priority(i) < priority(d)))
          d = i;
    }
    int a = slot(o.a), b = slot(o.b);
    if (max({a, b, d}) >= 48)
      throw runtime_error("register allocation");
    code.push_back({o.op, a, b, d});
    last[a] = last[b] = last[d] = code.size();
    reg[d] = o.v;
    goals.erase(o.v);
  }
  void index() {
    one.clear();
    for (N a : reg)
      if (a)
        one[a] = {' ', 0, 0, a};
    auto add = [&](char c, N a, N b, N v) {
      if (v > 0 && v <= limit)
        one.emplace(v, Op{c, a, b, v});
    };
    for (N a : reg)
      for (N b : reg)
        if (b && a >= b) {
          add('+', a, b, a + b);
          add('-', a, b, a - b);
          if (a <= limit / b)
            add('*', a, b, a * b);
          if (a % b == 0)
            add('/', a, b, a / b);
        }
  }
  // Work from n back to q using n = q*d +/- r.
  Plan search(N target) {
    // Look for a balanced expression (a op b) op (c op d).
    if (diverse) {
      for (auto &[x, l] : one)
        if (l.op != ' ') {
          auto join = [&](N y, char op) -> Plan {
            auto it = one.find(y);
            if (it == one.end() || it->second.op == ' ')
              return {};
            return {l, it->second, {op, x, y, target}};
          };
          Plan p = join(target - x, '+');
          if (p.empty())
            p = join(x - target, '-');
          if (p.empty() && target % x == 0)
            p = join(target / x, '*');
          if (p.empty() && x % target == 0)
            p = join(x / target, '/');
          if (!p.empty())
            return p;
        }
    }
    vector<N> factors = reg;
    if (global) {
      // Try additional cheap multipliers tailored to the current target.
      vector<pair<double, N>> extra;
      for (auto &[v, o] : one)
        if (o.op != ' ' && v >= 17 && v <= target) {
          N r = target % v;
          if (!r || one.count(r) || one.count(v - r))
            extra.emplace_back(-(log2(double(v)) + (r ? 0 : 8) + benefit(v)),
                               v);
        }
      partial_sort(extra.begin(), extra.begin() + min<size_t>(16, extra.size()),
                   extra.end());
      for (size_t i = 0; i < min<size_t>(16, extra.size()); i++)
        factors.push_back(extra[i].second);
    }
    vector<State> beam = {{target, 0, 0, {}}};
    Plan best;
    int bound = 500;
    while (!beam.empty()) {
      vector<State> next;
      unordered_map<N, int> seen;
      for (auto &s : beam) {
        N n = s.n;
        if (one.count(n)) {
          auto o = one.at(n);
          int cost = s.cost + (o.op != ' ');
          if (cost < bound) {
            bound = cost;
            best = s.reverse;
            if (o.op != ' ')
              best.push_back(o);
          }
          continue;
        }
        // Finish in two instructions when a register and a one-step operand
        // suffice.
        if (two_step) {
          if (s.cost + 2 >= bound)
            continue;
          for (N a : reg)
            if (a) {
              auto finish = [&](N b, char op, bool swap = false) {
                auto it = one.find(b);
                if (it == one.end() || s.cost + 2 >= bound)
                  return;
                bound = s.cost + 2;
                best = s.reverse;
                best.push_back({op, swap ? b : a, swap ? a : b, n});
                if (it->second.op != ' ')
                  best.push_back(it->second);
              };
              finish(n - a, '+');
              finish(a - n, '-');
              finish(n + a, '-', true);
              if (n % a == 0)
                finish(n / a, '*');
              if (a % n == 0)
                finish(a / n, '/');
              if (n <= limit / a)
                finish(n * a, '/', true);
              if (bound == s.cost + 2)
                break;
            }
          if (s.cost + 2 >= bound)
            continue;
        }
        for (N d : factors)
          if (d > 1 && d <= n) {
            for (int up = 0; up < 2; up++) {
              N q = n / d + up, r = abs(n - q * d);
              if (q >= n || q * d > limit || (up && n % d == 0))
                continue;
              auto it = one.find(r);
              if (r && it == one.end())
                continue;
              bool build = one.at(d).op != ' ';
              int cost =
                  s.cost + 1 + build + (r ? 1 + (it->second.op != ' ') : 0);
              if (cost >= bound || (seen.count(q) && seen[q] <= cost))
                continue;
              seen[q] = cost;
              double rank =
                  cost + (one.count(q) ? 0 : log2(double(q)) * weight);
              next.push_back({q, cost, rank, s.reverse});
              auto &p = next.back().reverse;
              if (r)
                p.push_back({up ? '-' : '+', q * d, r, n});
              p.push_back({'*', q, d, q * d});
              if (build)
                p.push_back(one.at(d));
              if (r && it->second.op != ' ')
                p.push_back(it->second);
            }
          }
      }
      sort(next.begin(), next.end(), [](auto &a, auto &b) {
        return tie(a.rank, a.n) < tie(b.rank, b.n);
      });
      beam.clear();
      set<N> used;
      for (auto &s : next)
        if (used.insert(s.n).second) {
          beam.push_back(move(s));
          if ((int)beam.size() == width)
            break;
        }
    }
    reverse(best.begin(), best.end());
    return best;
  }
  void run(bool descending) {
    set<N> prepared;
    for (auto v : reg)
      goals.erase(v);
    while (!goals.empty()) {
      index();
      auto hit = find_if(goals.begin(), goals.end(),
                         [&](N n) { return one.count(n); });
      if (hit != goals.end()) {
        emit(one.at(*hit), {});
        continue;
      }
      // Keep a small reusable digit table, including 1 from exact division.
      bool built = false;
      for (N i = 1; i <= min<N>(base, limit); i++)
        if (slot(i) == 48) {
          emit(one.at(i), {});
          built = true;
          break;
        }
      if (built)
        continue;
      N target = descending ? *goals.rbegin() : *goals.begin();
      Plan p;
      if (global) {
        connections();
        p = joint();
        for (N x : order)
          if (goals.count(x)) {
            target = x;
            break;
          }
        // Choose reusable powers only when several remaining targets benefit.
        if (p.empty() && goals.size() > 6) {
          for (N x : {16, 256, 65536})
            if (!prepared.count(x) && one.count(x) && slot(x) == 48 &&
                count_if(goals.begin(), goals.end(), [&](N n) {
                  return n > x && (n % x == 0 || one.count(n % x) ||
                                   one.count(x - n % x));
                }) >= 4) {
              prepared.insert(x);
              p = {one.at(x)};
              break;
            }
        }
      }
      if (p.empty())
        p = search(target);
      if (p.empty())
        throw runtime_error("no plan");
      execute(p);
    }
  }
};
int main() {
  int k, t, desc;
  Machine m;
  if (!(cin >> m.limit >> k >> t >> m.base >> m.width >> desc >> m.two_step))
    return 1;
  m.reg.resize(48);
  for (int i = 0; i < k; i++)
    cin >> m.reg[i];
  while (t--) {
    N x;
    cin >> x;
    m.goals.insert(x);
    m.order.push_back(x);
  }
  if (desc >= 2) {
    m.diverse = desc == 3;
    m.pairs = desc == 4;
    m.global = true;
    cin >> m.weight;
  }
  m.run(desc);
  cout << "[";
  for (size_t i = 0; i < m.code.size(); i++) {
    auto o = m.code[i];
    if (i)
      cout << ",";
    cout << "[\"" << o.op << "\"," << o.a << "," << o.b << "," << o.v << "]";
  }
  cout << "]\n";
}
