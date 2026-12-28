import requests
from flask import Blueprint
from flask import Response
from flask import render_template
from flask import request

from .bypass import bypass_paywall
from .safety import validate_url


main = Blueprint("main", __name__)


@main.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        url = request.form.get("url", "").strip()
        if url:
            try:
                validate_url(url)
                content = bypass_paywall(url)
                return Response(content, content_type="text/html; charset=utf-8")
            except ValueError as exc:
                return render_template("index.html", error=str(exc)), 400
            except requests.RequestException:
                return (
                    render_template(
                        "index.html", error="Failed to fetch the requested URL."
                    ),
                    502,
                )

    return render_template("index.html")
