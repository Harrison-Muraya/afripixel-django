(function () {
  var cfg = window.AFRIPixelBlogEditor || {};
  var form = document.querySelector("[data-blog-form]");
  if (!form) return;

  var titleInput = form.querySelector("[data-post-title]");
  var seoTitle = form.querySelector("[data-seo-title]");
  var featuredPreview = form.querySelector("[data-featured-preview]");
  var featuredImg = form.querySelector("[data-featured-img]");
  var featuredFile = form.querySelector("[data-featured-file]");
  var featuredRemove = form.querySelector("[data-featured-remove]");
  var featuredRemoveFlag = form.querySelector("[data-featured-remove-flag]");

  function showFeaturedPreview(src) {
    if (!src) {
      if (featuredPreview) featuredPreview.hidden = true;
      return;
    }
    if (featuredImg) featuredImg.src = src;
    if (featuredPreview) featuredPreview.hidden = false;
  }

  if (featuredFile) {
    featuredFile.addEventListener("change", function () {
      var file = featuredFile.files && featuredFile.files[0];
      if (!file) return;
      if (featuredRemoveFlag) featuredRemoveFlag.value = "0";
      var reader = new FileReader();
      reader.onload = function (e) {
        showFeaturedPreview(e.target.result);
      };
      reader.readAsDataURL(file);
    });
  }

  if (featuredRemove) {
    featuredRemove.addEventListener("click", function () {
      if (featuredFile) featuredFile.value = "";
      if (featuredRemoveFlag) featuredRemoveFlag.value = "1";
      if (featuredPreview) featuredPreview.hidden = true;
    });
  }

  if (titleInput && seoTitle) {
    titleInput.addEventListener("blur", function () {
      if (!seoTitle.value.trim() && titleInput.value.trim()) {
        seoTitle.value = titleInput.value.trim() + " | AfriPixel";
      }
    });
  }

  form.addEventListener("submit", function () {
    if (window.tinymce) {
      tinymce.triggerSave();
    }
  });

  if (!window.tinymce) {
    console.warn("TinyMCE failed to load.");
    return;
  }

  var init = {
    selector: "#content-editor",
    menubar: false,
    height: 560,
    plugins: "lists link image table code fullscreen autoresize",
    toolbar:
      "undo redo | blocks | bold italic underline strikethrough | bullist numlist blockquote | link image table | alignleft aligncenter alignright | removeformat code fullscreen",
    branding: false,
    promotion: false,
    resize: true,
    convert_urls: false,
    relative_urls: false,
    content_style:
      "body{font-family:DM Sans,Segoe UI,sans-serif;font-size:16px;line-height:1.65;color:#1e293b;padding:12px 16px;}",
  };

  if (!cfg.useCloud) {
    init.license_key = "gpl";
  }

  if (cfg.uploadUrl) {
    init.automatic_uploads = true;
    init.images_upload_handler = function (blobInfo) {
      return new Promise(function (resolve, reject) {
        var fd = new FormData();
        fd.append("file", blobInfo.blob(), blobInfo.filename());
        fetch(cfg.uploadUrl, { method: "POST", body: fd, credentials: "same-origin" })
          .then(function (r) {
            return r.json();
          })
          .then(function (data) {
            if (data.location) resolve(data.location);
            else reject("Upload failed");
          })
          .catch(function () {
            reject("Upload failed");
          });
      });
    };
  }

  tinymce.init(init);
})();
