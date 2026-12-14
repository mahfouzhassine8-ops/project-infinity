// Exercise the signed native ledger, with the lock owner and CPython callback
// ordering supplied by this harness. No Python or Android application runs.
#define INFINITY_DATABASE_BARRIER_TEST
#include <cassert>
#include <cstring>
#include <iostream>
#include <sys/file.h>
#include "dbwrappers/InfinityDatabaseBarrier.h"

namespace L = InfinityScriptPersistence;
namespace B = InfinityDatabaseBarrier;
static int denied = -1;
static int hits = 0;
static int reason = EACCES;
static bool noRead = false;
extern "C" ssize_t __real_read(int,void*,size_t);
extern "C" ssize_t __wrap_read(int fd,void* buf,size_t size)
{
  if (noRead) { errno = EACCES; return -1; }
  return __real_read(fd,buf,size);
}
extern "C" int __real_fstat(int, struct stat*);
extern "C" int __wrap_fstat(int fd, struct stat* st)
{
  if (denied >= 0 && fd == denied)
  {
    ++hits;
    errno = reason;
    return -1;
  }
  return __real_fstat(fd, st);
}

int main(int argc, char** argv)
{
  assert(argc == 3);
  const std::string mode = argv[1];
  const bool corrected = std::string(argv[2]) == "candidate";
#if defined(CANDIDATE)
  if (mode == "parser")
  {
    auto parse = [](const std::string& data){return L::FlockInfoInode(data.data(), data.size());};
    assert(parse("pos:\t0\nino:\t43777\n") == 43777);
    assert(!parse("pos:\t0\nino:\t43777"));
    assert(!parse("pos:\t0\nino:\t18446744073709551616\n"));
    assert(!parse("pos:\t0\nino:\t-1\n"));
    assert(!parse("pos:\t0\nino:\t1junk\n"));
    assert(!parse("pos:\t0\nino:\t0\n"));
    assert(!parse("pos:\t0\nno_ino:\t1\n"));
    std::cout<<"parser checks passed"<<std::endl;
    return 0;
  }
#endif
  const bool reuse = mode == "reuse" || mode == "reuse-dup" || mode == "reuse-same";
  const bool duplicate = mode == "reuse-dup" || mode == "denied-dup";
  char cwd[PATH_MAX];
  assert(getcwd(cwd, sizeof(cwd)));
  const std::string root = cwd;
  const auto path = root + "/embedded-settings.lock";
  const int other = ::open("/dev/null", O_RDONLY | O_CLOEXEC);
  const int fd = ::open(path.c_str(), O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC, 0600);
  assert(other >= 0 && fd >= 0 && ::flock(fd, LOCK_EX | LOCK_NB) == 0);
  const int alias = duplicate ? ::dup(fd) : -1;
  if (duplicate) assert(alias >= 0);
  L::Admit(22, "script.infinityqa.locks:service.py");
  L::Observed(22);
  L::protectedWriteOwner = 22;
  auto key = L::FlockKey(fd);
  L::SetProtectedTransaction(key, path, true, "file_lock_transaction");
  auto token = L::BeginProtectedOperation(22, {L::NonPersistentTarget()}, "close", false, false, fd);
  L::protectedWriteToken = token;
  noRead = mode == "missing-pre";
  assert(token && L::ClosingFlock(fd) == key);
  noRead = false;
  L::InvalidateDescriptor(fd, token);
  if (mode != "borrowed")
    assert(::close(fd) == 0);
  // Exactly between raw close and its success callback. Filling a recycled
  // slot cannot release the original lock if another handle still owns it.
  if (reuse)
  {
    if (mode == "reuse-same")
      assert(::open(path.c_str(), O_RDONLY | O_CLOEXEC) == fd);
    else
      assert(::dup2(other, fd) == fd);
  }
  if (mode != "unconfirmed")
    L::ConfirmFlockClose(fd, token, key);
  L::protectedWriteToken = 0;
  L::EndProtectedOperation(token);
  L::Retired(22);
  assert(L::TakeInterpreterRetirement(22));
  assert(L::BeginWriteProtection(11, {root}, {}));
  assert(L::CloseParticipantWrites(11));
  assert(B::Begin(11));
  if (mode == "denied-dup") denied = alias;
  if (mode == "denied" || mode == "missing-pre" || mode == "missing-final" ||
      mode == "other-error" || mode == "denied-perm") denied = other;
  if (mode == "other-error") reason = EIO;
  if (mode == "denied-perm") reason = EPERM;
  noRead = mode == "missing-final";
  auto status = B::GetSnapshot();
  const auto& tx = L::Get().protection.transactions;
  std::cout << mode << " ready=" << status.Ready() << " denied=" << hits
            << " record=" << (tx.empty() ? "none" : tx.count(key) ? "ordinary" : "retired")
            << std::endl;
  if (denied >= 0) assert(hits > 0);
  bool expected = mode == "control" || (corrected && (mode == "reuse" ||
      mode == "denied" || mode == "denied-perm"));
  assert(status.Ready() == expected);
  if (!expected)
  {
    assert(!B::Seal(11) && !L::SealEssentialWrites(11) && !L::EssentialWritesAuthorized(11));
    if (!duplicate && mode != "denied") return 0;
    denied = -1;
    if (duplicate)
    {
      assert(!B::GetSnapshot().Ready());
      assert(::close(alias) == 0);
      if (!corrected && reuse) return 0;
    }
  }
  assert(B::GetSnapshot().Ready() && B::Seal(11) && L::SealEssentialWrites(11));
  assert(L::EssentialWritesAuthorized(11));
}
