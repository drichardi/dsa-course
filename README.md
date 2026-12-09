# Course website for Data Structures and Algorithms

Source of the course website for Data Structures and Algorithms at Punahou
School, published at <https://drichardi.github.io/dsa-course/>.

The site is built with [Jekyll](https://jekyllrb.com/) and the
[Just the Class](https://github.com/kevinlin1/just-the-class) template, a
course template for the [Just the Docs](https://just-the-docs.com/) theme.
Every push to `main` builds and publishes it through the workflow in
`.github/workflows/pages.yml`.

## Building it locally

With Ruby 3.3 and Bundler installed:

```
bundle config set --local path vendor/bundle
bundle install
bundle exec jekyll serve
```

Then open <http://localhost:4000>.

## License

See [LICENSE.md](LICENSE.md). In short: text and original figures are
licensed under CC BY-NC-SA 4.0, code under the MIT license, and images from
other sources keep their own licenses.
