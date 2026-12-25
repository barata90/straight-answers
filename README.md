# Straight Answers

**Can you fool a survey panel? And can you trust what it says?**

An online panel survey with 35,512 interviews in the UAE, Saudi Arabia and Indonesia, twelve waves from April to September 2020. A client asks whether shoppers are coming back. This project checks who answered, corrects for who did not, and then gives the answer.

**[Open the site](https://straight-answers.vercel.app)** | [Live report in NusaBI](https://straight-answers.vercel.app/report) | [The job ad, line by line](https://straight-answers.vercel.app/job-ad) | [Walk-through notebook](notebooks/walkthrough.ipynb)

![An answer sheet filled in at random, flagged by the AI model](docs/home.webp)

## What came out

| Question | Answer |
| --- | --- |
| Are shoppers coming back? | Yes. From May to September the share that avoids shops fell by 19 points in the UAE, 15 in Saudi Arabia and 6 in Indonesia |
| Did UAE shoppers hide in May? | Probably not. Seventeen of twenty answers rose by more than ten points at once, and the respondents changed too. That points at the panel |
| Is a textbook check enough? | One rule for impossible households would delete 59% of the Saudi interviews. The people look fine. The question does not |
| Can an AI model spot fakes? | It finds 98% of random clicks without having seen a fake. A bot that knows how answers hang together gets past it five times out of six |
| How much is a thousand interviews worth? | 644 in the UAE, after weighting |
| Do women hold back more? | In May by 21 points in Saudi Arabia. In September no longer |

## What is here

| Folder | Content |
| --- | --- |
| [`panel/`](panel) | Loading, quality checks, the masked model, planted fakes, raking, weighted tests, tracking, regression, drivers, segments, banner tables |
| [`nusabi/`](nusabi) | The report for [NusaBI](https://nusabi.vercel.app), the business intelligence tool I built: six tables, 22 measures, four pages |
| [`site/`](site) | The website without a framework, the model in plain JavaScript, and an MCP server for AI assistants |
| [`notebooks/`](notebooks) | The analysis in one notebook that writes its own interpretation |
| [`tests/`](tests), [`site/tests/`](site/tests) | The statistics against statsmodels, the browser model against PyTorch, and every marked number in the text against the data |

## The model

A network with about 45,000 weights reads the twenty answers of an interview. It hides one answer, predicts it from the other nineteen, and measures its surprise in bits. The average over all twenty is the score. It learns from real interviews only. Two copies are trained on two halves, and each interview is judged by the copy that has not seen it. The limit lets it point at 5% of the real interviews in each market.

I also trained a classifier on examples of fakes. It found 91% of random clickers when it had seen some and 5% when it had not, so it is not used.

## Run it

```bash
pip install -e ".[dev]"
python -m panel.build        # downloads the three files, about a minute of work after that
python -m nusabi.report      # the dashboard
pytest

cd site && npm install && npm run build && npm test
python3 -m http.server --directory public 8000
```

## Ask it from an AI assistant

Connect any client of the Model Context Protocol to `https://straight-answers.vercel.app/api/mcp`. It offers five read-only tools: list the questions, look up a share, compare two groups, plan a sample, judge an interview. It refuses comparisons of groups that share respondents and warns about small bases.

## Data and limits

Jones, Sarah P., Imperial College London Big Data Analytical Unit and YouGov Plc. 2020, *Imperial College London YouGov Covid Data Hub, v1.0*, YouGov Plc, April 2020. [Source](https://github.com/YouGov-Data/covid-19-tracker).

* YouGov holds the copyright and offers the files for education and academic research. The respondent files are therefore **not** in this repository. The build downloads them to `data/`, which git ignores. This repository and the site hold grouped figures, with at least 50 interviews behind each share, and a trained model.
* The waves are separate samples. Nobody can be followed over time.
* The file has no starting time. The check for speeding is written and tested, but not used.
* The margins behind the weights are not published, and I could not rebuild the weights from gender, age and region.
* That the UAE panel changed after wave 2 is my conclusion from the data. The provider has not confirmed it.
* Neither YouGov nor Imperial College London has reviewed this work.

The code is under the [MIT licence](LICENSE). The licence does not cover the survey data. I built this project with an AI coding assistant.

Amrin Barata, statistician at Statistics Indonesia (BPS) and master's student in artificial intelligence at Universitas Syiah Kuala
