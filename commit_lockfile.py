import os
import subprocess

import click
import github


def _get_repo_owner_and_name():
    res = subprocess.run(
        ["git", "remote", "get-url", "--push", "origin"],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    parts = res.stdout.strip().split("/")
    parts[-1] = parts[-1].removesuffix(".git")
    return parts[-2], parts[-1]


def _get_current_branch():
    res = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return res.stdout.strip()


def _commit_via_cli(git_user_name, git_user_email, lock_file, owner, repo, branch):
    subprocess.run(
        ["git", "config", "set", "user.email", git_user_email],
        check=True,
    )
    subprocess.run(
        ["git", "config", "set", "user.name", git_user_name],
        check=True,
    )
    subprocess.run(
        ["git", "add", lock_file],
        check=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "relock w/ conda-lock"],
        check=True,
    )
    subprocess.run(
        [
            "git",
            "push",
            f"https://x-access-token:{os.environ['GH_TOKEN']}@github.com/{owner}/{repo}.git",
            f"{branch}:{branch}",
        ],
        check=True,
    )


def _commit_via_api(git_user_name, git_user_email, lock_file, owner, repo, branch):
    gh = github.Github(auth=github.Auth.Token(os.environ["GH_TOKEN"]))
    repo = gh.get_repo(f"{owner}/{repo}")

    contents = repo.get_contents(lock_file, ref=branch)
    with open(lock_file, "r") as f:
        new_lockfile_content = f.read()

    res = repo.update_file(
        contents.path,
        "relock w/ conda-lock",
        new_lockfile_content,
        contents.sha,
        branch=branch,
        author=github.InputGitAuthor(git_user_name, git_user_email),
        committer=github.InputGitAuthor(git_user_name, git_user_email),
    )
    print(
        f"Updated w/ commit {res['commit'].sha}",
        flush=True,
    )


@click.command()
@click.option("--lock-file", required=True, type=click.Path())
@click.option("--git-user-name", required=True, type=str)
@click.option("--git-user-email", required=True, type=str)
def main(
    lock_file,
    git_user_name,
    git_user_email,
):
    repo_owner, repo_name = _get_repo_owner_and_name()
    branch = _get_current_branch()
    print(
        f"Updating '{lock_file}' in '{repo_owner}/{repo_name}' on branch '{branch}'...",
        flush=True,
    )

    try:
        _commit_via_api(
            git_user_name, git_user_email, lock_file, repo_owner, repo_name, branch
        )
    except Exception:  # noqa: BLE001
        print("Failed to commit via API, trying via CLI...", flush=True)
        _commit_via_cli(
            git_user_name, git_user_email, lock_file, repo_owner, repo_name, branch
        )


if __name__ == "__main__":
    main()
