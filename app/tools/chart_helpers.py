# Our server never imports this file. python_tool.py reads it as plain text and puts it
# at the top of the sandbox script, so bar_chart and line_chart exist inside the sandbox.


def _build_helpers():
    state = {"count": 0}
    max_charts = 3
    max_points = 200

    def _prepare(labels, values):
        labels = [str(x)[:30] for x in labels]
        values = [float(v) for v in values]
        if not values:
            raise ValueError("No data to plot.")
        if len(labels) != len(values):
            raise ValueError("labels and values must have the same length.")
        if len(values) > max_points:
            raise ValueError("Too many points (max 200). Group or limit the data first.")
        return labels, values

    def _new_figure():
        if state["count"] >= max_charts:
            raise ValueError("Too many charts (max 3).")
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(7, 4))
        return plt, fig, ax

    def _save(plt, fig, ax, title, xlabel, ylabel):
        ax.set_title(str(title)[:80])
        ax.set_xlabel(str(xlabel)[:40])
        ax.set_ylabel(str(ylabel)[:40])
        ax.tick_params(axis="x", labelrotation=45)
        fig.tight_layout()
        state["count"] += 1
        fig.savefig("chart_%d.png" % state["count"], dpi=100)  # fixed name, in the throwaway folder
        plt.close(fig)
        print("Chart %d created." % state["count"])

    def bar_chart(labels, values, title="", xlabel="", ylabel=""):
        labels, values = _prepare(labels, values)
        plt, fig, ax = _new_figure()
        ax.bar(labels, values)
        _save(plt, fig, ax, title, xlabel, ylabel)

    def line_chart(labels, values, title="", xlabel="", ylabel=""):
        labels, values = _prepare(labels, values)
        plt, fig, ax = _new_figure()
        ax.plot(labels, values, marker="o")
        _save(plt, fig, ax, title, xlabel, ylabel)

    return bar_chart, line_chart


bar_chart, line_chart = _build_helpers()
del _build_helpers