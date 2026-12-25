// Search value DAGs. Register allocation and exact replay are handled by
// hybrid.py.
#include <bits/stdc++.h>
using namespace std;
using N = long long;
struct Rule {
  int a, b;
  char op;
  bool operator==(const Rule &r) const {
    return a == r.a && b == r.b && op == r.op;
  }
};
using State = vector<int>; // index of each selected rule, or -1 for absent
struct Search {
  mt19937 rng;
  int inputs, base, n;
  N limit;
  vector<N> values;
  unordered_map<N, int> id;
  vector<vector<Rule>> rules;
  vector<int> goals;
  vector<State> parents, pool;
  vector<pair<int, State>> winners;
  long long trials[3] = {}, changes[3] = {}, uphill = 0;
  int pick(int size) { return rng() % size; }
  double unit() { return generate_canonical<double, 32>(rng); }
  int node(N x) {
    auto [it, ok] = id.emplace(x, values.size());
    if (ok) {
      values.push_back(x);
      rules.emplace_back();
    }
    return it->second;
  }
  int add(int v, Rule r) {
    if ((r.op == '+' || r.op == '*') && r.a > r.b)
      swap(r.a, r.b);
    auto &rs = rules[v];
    auto it = find(rs.begin(), rs.end(), r);
    if (it != rs.end())
      return it - rs.begin();
    rs.push_back(r);
    return rs.size() - 1;
  }
  // Generate all direct combinations, plus new intermediates connecting
  // multiple outputs.
  void build() {
    int m = values.size();
    unordered_map<N, Rule> fresh;
    auto emit = [&](N x, Rule r) {
      if (x <= 0 || x > limit)
        return;
      auto it = id.find(x);
      if (it == id.end())
        fresh.emplace(x, r);
      else if (it->second >= inputs && it->second != r.a && it->second != r.b)
        add(it->second, r);
    };
    for (int i = 0; i < m; i++)
      for (int j = i; j < m; j++) {
        N a = values[i], b = values[j];
        emit(a + b, {i, j, '+'});
        emit(a - b, {i, j, '-'});
        emit(b - a, {j, i, '-'});
        if (a <= limit / b)
          emit(a * b, {i, j, '*'});
        if (a % b == 0)
          emit(a / b, {i, j, '/'});
        if (b % a == 0)
          emit(b / a, {j, i, '/'});
      }
    unordered_map<N, vector<pair<int, Rule>>> links;
    for (int v = inputs; v < m; v++)
      for (int i = 0; i < m; i++)
        if (i != v) {
          N t = values[v], a = values[i];
          auto link = [&](N x, Rule r) {
            auto it = fresh.find(x);
            if (it != fresh.end() && it->second.a != v && it->second.b != v)
              links[x].push_back({v, r});
          };
          link(t - a, {i, -1, '+'});
          link(t + a, {-1, i, '-'});
          link(a - t, {i, -1, '-'});
          if (t % a == 0)
            link(t / a, {i, -1, '*'});
          if (a % t == 0)
            link(a / t, {i, -1, '/'});
          if (t <= limit / a)
            link(t * a, {-1, i, '/'});
        }
    vector<N> keys;
    for (auto &[x, l] : links)
      if (l.front().first != l.back().first)
        keys.push_back(x);
    sort(keys.begin(), keys.end(), [&](N a, N b) {
      return links.at(a).size() > links.at(b).size() ||
             (links.at(a).size() == links.at(b).size() && a < b);
    });
    if (keys.size() > 128)
      keys.resize(128);
    for (N x : keys) {
      int k = node(x);
      add(k, fresh.at(x));
      for (auto [v, r] : links.at(x)) {
        if (r.a < 0)
          r.a = k;
        else
          r.b = k;
        add(v, r);
      }
    }
    n = values.size();
    for (auto &s : parents)
      s.resize(n, -1);
  }
  int size(const State &s) {
    return count_if(s.begin(), s.end(), [](int r) { return r >= 0; });
  }
  // Reconstruct from the goals. Reject cycles and discard unneeded operations.
  bool trim(State &s) {
    vector<char> mark(n);
    auto visit = [&](auto &&self, int v) -> bool {
      if (v < inputs || mark[v] == 2)
        return true;
      if (mark[v] || s[v] < 0)
        return false;
      mark[v] = 1;
      auto r = rules[v][s[v]];
      if (!self(self, r.a) || !self(self, r.b))
        return false;
      mark[v] = 2;
      return true;
    };
    for (int v : goals)
      if (!visit(visit, v))
        return false;
    for (int i = inputs; i < n; i++)
      if (!mark[i])
        s[i] = -1;
    return true;
  }
  void graft(State &s, const State &donor, int v, bool force) {
    if (v < inputs || donor[v] < 0 || (!force && s[v] >= 0))
      return;
    s[v] = donor[v];
    auto r = rules[v][s[v]];
    graft(s, donor, r.a, false);
    graft(s, donor, r.b, false);
  }
  // Remove a connected region, then relax randomized arithmetic costs to repair
  // it.
  void repair(State &s, const vector<int> &live) {
    vector<vector<int>> adj(n);
    for (int v : live) {
      auto r = rules[v][s[v]];
      for (int u : {r.a, r.b})
        if (u >= inputs) {
          adj[u].push_back(v);
          adj[v].push_back(u);
        }
    }
    vector<int> frontier = {live[pick(live.size())]};
    int left = min((int)live.size(), 20 + pick(31));
    while (left) {
      if (frontier.empty()) {
        for (int v : live)
          if (s[v] >= 0) {
            frontier.push_back(v);
            break;
          }
      }
      int i = pick(frontier.size()), v = frontier[i];
      frontier[i] = frontier.back();
      frontier.pop_back();
      if (s[v] < 0)
        continue;
      s[v] = -1;
      left--;
      for (int u : adj[v])
        if (s[u] >= 0)
          frontier.push_back(u);
    }
    vector<double> cost(n), weight(n);
    vector<int> missing;
    for (int i = inputs; i < n; i++)
      if (s[i] < 0) {
        missing.push_back(i);
        cost[i] = 1e20;
        weight[i] = 0.5 + unit();
      }
    shuffle(missing.begin(), missing.end(), rng);
    for (int pass = 0; pass < 40; pass++) {
      bool changed = false;
      for (int v : missing)
        for (int k = 0; k < (int)rules[v].size(); k++) {
          auto r = rules[v][k];
          double c = weight[v] + cost[r.a] + (r.a == r.b ? 0 : cost[r.b]);
          if (c < cost[v]) {
            s[v] = k;
            cost[v] = c;
            changed = true;
          }
        }
      if (!changed)
        break;
    }
  }
  void run(int rounds, int chains) {
    build();
    pool = parents;
    for (int chain = 0; chain < chains; chain++) {
      State cur = parents[chain % parents.size()];
      int score = size(cur);
      State elite = cur;
      int best = score;
      for (int step = 0; step < rounds; step++) {
        int mode = step % 10 == 0 ? 0 : step % 10 == 1 ? 1 : 2;
        trials[mode]++;
        State s = cur;
        vector<int> live;
        for (int i = inputs; i < n; i++)
          if (s[i] >= 0)
            live.push_back(i);
        if (live.empty())
          break;
        if (mode == 0)
          repair(s, live);
        else if (mode == 1) {
          const State &donor = pool[pick(pool.size())];
          int count = 1 + pick(max(1, (int)goals.size() / 3));
          while (count--)
            graft(s, donor, goals[pick(goals.size())], true);
        } else {
          int v = live[pick(live.size())];
          for (int j = 0; j < 12 && rules[v].size() < 2; j++)
            v = live[pick(live.size())];
          if (rules[v].size() < 2)
            continue;
          s[v] = (s[v] + 1 + pick(rules[v].size() - 1)) % rules[v].size();
          auto r = rules[v][s[v]];
          for (int u : {r.a, r.b})
            if (u >= inputs && s[u] < 0) {
              if (rules[u].size() == 1)
                s[u] = 0;
              else
                for (auto &p : parents)
                  if (p[u] >= 0) {
                    graft(s, p, u, false);
                    break;
                  }
            }
        }
        if (!trim(s) || s == cur)
          continue;
        changes[mode]++;
        int len = size(s);
        if (len < base && none_of(
                              winners.begin(), winners.end(),
                              [&](auto &w) { return w.second == s; })) {
          winners.push_back({len, s});
          sort(winners.begin(), winners.end());
          if (winners.size() > 8)
            winners.pop_back();
        }
        double temp = 2.5 * pow(0.02, double(step) / rounds);
        if (len <= score || unit() < exp((score - len) / temp)) {
          uphill += len > score;
          cur = move(s);
          score = len;
          if (score <= best) {
            elite = cur;
            best = score;
          }
          if (step % 32 == 0 && score <= base + 4) {
            if (pool.size() < parents.size() + 12)
              pool.push_back(cur);
            else
              pool[parents.size() + pick(12)] = cur;
          }
        }
      }
      pool.push_back(elite);
    }
    for (auto t : trials)
      cout << t << " ";
    for (auto t : changes)
      cout << t << " ";
    cout << uphill << " " << winners.size() << "\n";
    for (auto &[len, s] : winners) {
      cout << len << "\n";
      for (int v = inputs; v < n; v++)
        if (s[v] >= 0) {
          auto r = rules[v][s[v]];
          cout << values[v] << " " << r.op << " " << values[r.a] << " "
               << values[r.b] << "\n";
        }
    }
  }
};
int main() {
  ios::sync_with_stdio(false);
  Search s;
  int seed, rounds, chains, ng, np;
  if (!(cin >> seed >> rounds >> chains >> s.limit >> s.base >> s.inputs >>
        ng >> np))
    return 1;
  s.rng.seed(seed);
  for (int i = 0; i < s.inputs; i++) {
    N x;
    cin >> x;
    s.node(x);
  }
  for (int i = 0; i < ng; i++) {
    N x;
    cin >> x;
    s.goals.push_back(s.node(x));
  }
  for (int i = 0; i < np; i++) {
    int len;
    cin >> len;
    State p;
    while (len--) {
      N x, a, b;
      char op;
      cin >> x >> op >> a >> b;
      int v = s.node(x), u = s.node(a), w = s.node(b);
      p.resize(s.values.size(), -1);
      p[v] = s.add(v, {u, w, op});
    }
    s.parents.push_back(move(p));
  }
  if (!cin)
    return 1;
  s.run(rounds, chains);
}
