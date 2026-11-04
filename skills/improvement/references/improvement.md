# Improving from a run

Turn the problems of one finished run into proposals a person can review and merge. The run changes nothing itself.

## Which problems to act on

- [ ] **Repeats.** The same failure at least twice in the run (the same source refused, the same step redone, the same parser fixed by hand), or once in this run and again in the previous run's note
- [ ] **Fixable in the repository.** The fix is a skill instruction, a tool description or a script. A data source that was down, a rate limit or a model that ignored a clear instruction is not fixed by a proposal: report it as a finding and write none
- [ ] **Silent, wrong or ignored.** Say which: the skill does not cover the case, says the wrong thing, or says the right thing and the run did not follow it. Only the first two are fixed by editing; for the third, say so in the note
- [ ] **Worth the change.** A proposal that would save time or lift a count the intent measures; not a rewording

## Proposals

- [ ] **One per problem**, with: the problem and its run file, the cause, the file to change, the change, and the check that shows it worked
- [ ] **A skill change** is staged with the skill tool: the skill's own name and the smallest edit. Do not create a skill that duplicates an existing one; extend it
- [ ] **A script** is written to `/opt/data/proposals/<run>/` and run in the sandbox on the run's own inputs before it is proposed; the note gives the command and what it printed. A script that cannot be tested is marked untested
- [ ] **A tool description or any other file** is a unified diff in `/opt/data/proposals/<run>/<name>.patch` against the repository path
- [ ] A skill states what to do, not which tool does it: tool advice belongs in the tool's description

## Never propose

- A change that lowers a minimum, skips the content check, relaxes the completion rule or hides a gap
- A change that adds a source the run could not read, or a figure the run did not find
- A change to a secret, a credential, a model or a deployment setting
- A change that makes the run less reproducible (a skill that depends on what an earlier run left in the volume)

## Output contract

Body at most 8,000 Unicode code points.

```markdown
## 改进建议：<运行目录>

**运行：** <路径> ｜ **依据：** <评估文件或交接文件>
**结论：** <一句话：有几条建议，最重要的一条是什么>

### 问题与原因
| # | 问题 | 证据（文件与位置） | 原因 | 是否可由仓库修复 |
### 建议
| # | 修改的文件 | 修改 | 如何验证 | 测试结果 |
### 不提出建议的问题
<数据源、限流或模型未遵循指令等，及原因>
### 缺口
```
