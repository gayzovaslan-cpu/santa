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
  bool two_step;
  int slot(N n) { return find(reg.begin(), reg.end(), n) - reg.begin(); }
  void emit(Op o, const set<N> &keep) {
    if (slot(o.v) < 48)
      return;
    int d = slot(0);
    if (d == 48) {
      for (int i = 0; i < 48; i++)
        if (!keep.count(reg[i]) && (d == 48 || reg[i] > reg[d]))
          d = i;
    }
    int a = slot(o.a), b = slot(o.b);
    if (max({a, b, d}) >= 48)
      throw runtime_error("register allocation");
    code.push_back({o.op, a, b, d});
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
        for (N d : reg)
          if (d > 1 && d <= n) {
            for (int up = 0; up < 2; up++) {
              N q = n / d + up, r = abs(n - q * d);
              if (q >= n || q * d > limit || (up && n % d == 0))
                continue;
              auto it = one.find(r);
              if (r && it == one.end())
                continue;
              int cost = s.cost + 1 + (r ? 1 + (it->second.op != ' ') : 0);
              if (cost >= bound || (seen.count(q) && seen[q] <= cost))
                continue;
              seen[q] = cost;
              double rank = cost + (one.count(q) ? 0 : log2(double(q)) * 0.48);
              next.push_back({q, cost, rank, s.reverse});
              auto &p = next.back().reverse;
              if (r)
                p.push_back({up ? '-' : '+', q * d, r, n});
              p.push_back({'*', q, d, q * d});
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
      Plan p = search(target);
      if (p.empty())
        throw runtime_error("no plan");
      for (size_t i = 0; i < p.size(); i++) {
        set<N> keep;
        for (size_t j = i + 1; j < p.size(); j++) {
          keep.insert(p[j].a);
          keep.insert(p[j].b);
        }
        emit(p[i], keep);
      }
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
