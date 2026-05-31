from flask import Flask, render_template, request

app = Flask(__name__)


@app.route("/", methods=["GET", "POST"])
def index():

    if request.method == "POST":

        start = request.form.get("start")
        end = request.form.get("end")

        return render_template(
            "result.html",
            start=start,
            end=end
        )

    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True)