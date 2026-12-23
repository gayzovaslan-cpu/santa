// Search a cone using positive integer arithmetic. The caller supplies only
// independent inputs. Each line of output is a value-based plan, not registers.
#include <algorithm>
#include <bitset>
#include <cmath>
#include <fstream>
#include <iostream>
#include <unordered_map>
#include <unordered_set>
#include <vector>
using namespace std;
using N = long long;
struct Op {
  char op;
  N a, b, v;
};
using Plan = vector<Op>;
struct Search {
  N limit, target;
  int budget;
  vector<N> bank;
  unordered_map<N, Op> one;
  unordered_set<N> initial;
  vector<Plan> answers;
  // A cheap negative filter for the large number of failed lookups.
  bitset<1 << 21> present;
  size_t hash(N x) const {
    return (static_cast<unsigned long long>(x) * 11400714819323198485ULL) >> 43;
  }
  auto lookup(N x) { return present[hash(x)] ? one.find(x) : one.end(); }

  // All ways to solve t = a op b (or b op a) for positive b.
  template <class F> void back(N t, N a, F f) {
    if (t > a)
      f(t - a, Op{'+', a, t - a, t});
    if (a > t)
      f(a - t, Op{'-', a, a - t, t});
    if (a <= limit - t)
      f(t + a, Op{'-', t + a, a, t});
    if (t % a == 0)
      f(t / a, Op{'*', a, t / a, t});
    if (a % t == 0)
      f(a / t, Op{'/', a, a / t, t});
    if (a <= limit / t)
      f(a * t, Op{'/', a * t, a, t});
  }
  template <class F> void twice(N t, F f) {
    if (t % 2 == 0)
      f(t / 2, Op{'+', t / 2, t / 2, t});
    N x = sqrt((long double)t);
    while ((x + 1) * (x + 1) <= t)
      ++x;
    while (x * x > t)
      --x;
    if (x * x == t)
      f(x, Op{'*', x, x, t});
  }
  void accept(Plan p) {
    if ((int)p.size() > budget)
      return;
    // Eliminate duplicate computations within a witness.
    Plan q;
    for (auto o : p)
      if (!initial.count(o.v) &&
          none_of(q.begin(), q.end(), [&](Op a) { return a.v == o.v; }))
        q.push_back(o);
    if (!q.empty() && q.back().v == target)
      answers.push_back(q);
  }
  // Complete for expression trees costing at most three operations.
  // A step using its own previous result twice is included as well.
  void three(N t, const Plan &tail) {
    auto emit = [&](Plan p) {
      p.insert(p.end(), tail.begin(), tail.end());
      accept(p);
    };
    if (one.count(t))
      emit({one.at(t)});
    auto finish = [&](N y, Op end) {
      if (one.count(y))
        emit({one.at(y), end});
      if (budget < (int)tail.size() + 3)
        return;
      auto mid = [&](N x, Op m) {
        auto it = lookup(x);
        if (it != one.end())
          emit({it->second, m, end});
      };
      for (N a : bank)
        back(y, a, mid);
      twice(y, mid);
    };
    for (N b : bank)
      back(t, b, finish);
    twice(t, finish);
    if (budget < (int)tail.size() + 3)
      return;
    for (auto &[x, l] : one) {
      back(t, x, [&](N y, Op end) {
        auto it = lookup(y);
        if (it != one.end())
          emit({l, it->second, end});
        // DAG: use x again in both the second and third instruction.
        back(y, x, [&](N a, Op m) {
          if (a == x || initial.count(a))
            emit({l, m, end});
        });
      });
    }
  }
  void four(N t, const Plan &tail) {
    auto descend = [&](N x, Op op) {
      Plan rest = {op};
      rest.insert(rest.end(), tail.begin(), tail.end());
      three(x, rest);
    };
    for (N a : bank)
      back(t, a, descend);
    twice(t, descend);
    // Split (one instruction) op (two instructions).
    for (auto &[x, l] : one)
      back(t, x, [&](N y, Op end) {
        auto mid = [&](N z, Op m) {
          auto it = lookup(z);
          if (it == one.end())
            return;
          Plan p = {l, it->second, m, end};
          p.insert(p.end(), tail.begin(), tail.end());
          accept(p);
        };
        for (N a : bank)
          back(y, a, mid);
        twice(y, mid);
      });
  }
  void run(int extra, const char *dump) {
    for (N x : bank)
      for (N y : bank)
        if (x >= y) {
          auto put = [&](char c, N v) {
            if (v > 0 && v <= limit && !initial.count(v))
              one.emplace(v, Op{c, x, y, v});
          };
          put('+', x + y);
          put('-', x - y);
          if (x <= limit / y)
            put('*', x * y);
          if (x % y == 0)
            put('/', x / y);
        }
    for (auto &item : one)
      present.set(hash(item.first));
    if (dump) {
      ofstream out(dump);
      out.exceptions(ios::badbit | ios::failbit);
      for (auto &item : one)
        out << item.first << "\n";
      out.close();
    }
    three(target, {});
    if (budget >= 4 && answers.empty())
      four(target, {});
    if (budget >= 5 && answers.empty()) {
      // Wider branches are optional. Try cheap suffixes before deep expansion.
      vector<pair<N, Op>> suffix;
      for (N a : bank)
        back(target, a, [&](N x, Op o) {
          if (x < target)
            suffix.push_back({x, o});
        });
      sort(suffix.begin(), suffix.end(),
           [](auto &a, auto &b) { return a.first < b.first; });
      int count = 0;
      for (auto &[x, o] : suffix) {
        if (count++ >= extra)
          break;
        four(x, {o});
        if (budget >= 6) {
          int tried = 0;
          for (N a : bank)
            if (a > 1 && x % a == 0 && tried++ < extra)
              four(x / a, {{'*', a, x / a, x}, o});
        }
        if (!answers.empty())
          break;
      }
    }
    sort(answers.begin(), answers.end(),
         [](auto &a, auto &b) { return a.size() < b.size(); });
    cout << one.size() << " " << answers.size() << "\n";
    for (auto &p : answers) {
      cout << p.size();
      for (auto o : p)
        cout << " " << o.op << " " << o.a << " " << o.b << " " << o.v;
      cout << "\n";
    }
  }
};
int main(int argc, char **argv) {
  int n, extra;
  Search s;
  if (!(cin >> s.limit >> s.target >> s.budget >> extra >> n))
    return 1;
  while (n--) {
    N x;
    cin >> x;
    s.bank.push_back(x);
    s.initial.insert(x);
  }
  s.run(extra, argc > 1 ? argv[1] : nullptr);
}
