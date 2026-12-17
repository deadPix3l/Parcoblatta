from pydantic import BaseModel

class GithubSource(BaseModel):
    branch: str = "" # empty string is master/main
    repo: str
    host: str = "https://github.com/" #change if using gitlab/forgejo/other

class GitSource(BaseModel):
    branch: str = ""
